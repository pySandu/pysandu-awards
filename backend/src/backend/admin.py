from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.auth import require_admin
from backend.db import get_session
from backend.models import (
    Categoria,
    Desempate,
    Edicao,
    Indicado,
    Pessoa,
    Votante,
    Voto,
    VotoDesempate,
)
from backend.votacao import hash_token, novo_token

# Toda rota de administração e de revelação entra neste router (R20).
# Nenhuma resposta daqui traz hash de token ou votos individuais (R6).
router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)]
)

SessionDep = Annotated[Session, Depends(get_session)]
Nome = Annotated[str, Field(min_length=1, max_length=120)]
BALLON_DOR = "Ballon D'or"


def _commit(session: Session, conflito: str) -> None:
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, conflito) from None


def _get[T](session: Session, model: type[T], id: int, nome: str) -> T:
    obj = session.get(model, id)
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{nome} não encontrada(o).")
    return obj


# --- Saídas -----------------------------------------------------------------


class EdicaoOut(BaseModel):
    id: int
    ano: int
    encerrada: bool = False


class PessoaOut(BaseModel):
    id: int
    nome: str


class IndicadoOut(BaseModel):
    id: int
    nome: str
    pessoa_id: int | None


class CategoriaOut(BaseModel):
    id: int
    nome: str
    estado: str
    texto_livre: bool
    grupo: bool
    ballon_dor: bool
    indicados: list[IndicadoOut]


class VotanteOut(BaseModel):
    id: int
    pessoa_id: int
    nome: str
    tem_link: bool


class EdicaoDetalhe(EdicaoOut):
    categorias: list[CategoriaOut]
    votantes: list[VotanteOut]


class Link(BaseModel):
    votante_id: int
    nome: str
    token: str


def _categoria_out(c: Categoria) -> CategoriaOut:
    return CategoriaOut(
        id=c.id,
        nome=c.nome,
        estado=c.estado,
        texto_livre=c.texto_livre,
        grupo=c.grupo,
        ballon_dor=c.ballon_dor,
        indicados=[
            IndicadoOut(id=i.id, nome=i.nome, pessoa_id=i.pessoa_id)
            for i in sorted(c.indicados, key=lambda i: i.id)
        ],
    )


def _votante_out(v: Votante) -> VotanteOut:
    return VotanteOut(
        id=v.id,
        pessoa_id=v.pessoa_id,
        nome=v.pessoa.nome,
        tem_link=v.token_hash is not None,
    )


# --- Sessão e edições -------------------------------------------------------


@router.get("/sessao")
def sessao() -> dict[str, bool]:
    return {"autenticado": True}


@router.get("/edicoes")
def listar_edicoes(session: SessionDep) -> list[EdicaoOut]:
    edicoes = session.scalars(select(Edicao).order_by(Edicao.ano.desc()))
    return [_edicao_out(e) for e in edicoes]


class EdicaoIn(BaseModel):
    ano: int = Field(ge=2000, le=2100)


@router.post("/edicoes", status_code=201)
def criar_edicao(body: EdicaoIn, session: SessionDep) -> EdicaoOut:
    edicao = Edicao(ano=body.ano)
    edicao.categorias.append(Categoria(nome=BALLON_DOR, ballon_dor=True))
    session.add(edicao)
    _commit(session, f"A edição {body.ano} já existe.")
    return _edicao_out(edicao)


def _edicao_out(e: Edicao) -> EdicaoOut:
    return EdicaoOut(id=e.id, ano=e.ano, encerrada=e.encerrada_em is not None)


@router.post("/edicoes/{edicao_id}/encerrar")
def encerrar_edicao(edicao_id: int, session: SessionDep) -> EdicaoOut:
    """Os links deixam de valer; nada é apagado (R18)."""
    edicao = _get(session, Edicao, edicao_id, "Edição")
    edicao.encerrada_em = edicao.encerrada_em or func.now()
    session.commit()
    return _edicao_out(edicao)


@router.post("/edicoes/{edicao_id}/anonimizar")
def anonimizar_votos(edicao_id: int, session: SessionDep) -> EdicaoOut:
    """Desliga cada voto do hash do link; contagens e resultados ficam (R18, LGPD)."""
    edicao = _get(session, Edicao, edicao_id, "Edição")
    if edicao.encerrada_em is None:
        # Com a edição aberta, o amigo votaria de novo sem substituir o voto anterior.
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Encerre a edição antes de anonimizar."
        )
    categorias = select(Categoria.id).where(Categoria.edicao_id == edicao_id)
    session.execute(
        update(Voto).where(Voto.categoria_id.in_(categorias)).values(token_hash=None)
    )
    session.execute(
        update(VotoDesempate)
        .where(
            VotoDesempate.desempate_id.in_(
                select(Desempate.id).where(Desempate.categoria_id.in_(categorias))
            )
        )
        .values(token_hash=None)
    )
    session.commit()
    return _edicao_out(edicao)


@router.get("/edicoes/{edicao_id}")
def detalhar_edicao(edicao_id: int, session: SessionDep) -> EdicaoDetalhe:
    edicao = _get(session, Edicao, edicao_id, "Edição")
    categorias = session.scalars(
        select(Categoria)
        .where(Categoria.edicao_id == edicao_id)
        .options(selectinload(Categoria.indicados))
        .order_by(Categoria.ballon_dor, Categoria.ordem, Categoria.id)
    )
    votantes = session.scalars(
        select(Votante)
        .join(Pessoa)
        .where(Votante.edicao_id == edicao_id)
        .options(selectinload(Votante.pessoa))
        .order_by(Pessoa.nome)
    )
    return EdicaoDetalhe(
        **_edicao_out(edicao).model_dump(),
        categorias=[_categoria_out(c) for c in categorias],
        votantes=[_votante_out(v) for v in votantes],
    )


# --- Pessoas ----------------------------------------------------------------


class PessoaIn(BaseModel):
    nome: Nome


@router.get("/pessoas")
def listar_pessoas(session: SessionDep) -> list[PessoaOut]:
    return [
        PessoaOut(id=p.id, nome=p.nome)
        for p in session.scalars(select(Pessoa).order_by(Pessoa.nome))
    ]


@router.post("/pessoas", status_code=201)
def criar_pessoa(body: PessoaIn, session: SessionDep) -> PessoaOut:
    pessoa = Pessoa(nome=body.nome.strip())
    session.add(pessoa)
    session.commit()
    return PessoaOut(id=pessoa.id, nome=pessoa.nome)


@router.patch("/pessoas/{pessoa_id}")
def renomear_pessoa(pessoa_id: int, body: PessoaIn, session: SessionDep) -> PessoaOut:
    pessoa = _get(session, Pessoa, pessoa_id, "Pessoa")
    pessoa.nome = body.nome.strip()
    # Indicado guarda cópia do nome: corrigir o cadastro corrige as indicações.
    session.execute(
        update(Indicado).where(Indicado.pessoa_id == pessoa.id).values(nome=pessoa.nome)
    )
    session.commit()
    return PessoaOut(id=pessoa.id, nome=pessoa.nome)


@router.delete("/pessoas/{pessoa_id}", status_code=204)
def remover_pessoa(pessoa_id: int, session: SessionDep) -> None:
    _get(session, Pessoa, pessoa_id, "Pessoa")
    # DELETE direto, sem o ORM anular indicado.pessoa_id: a FK de votante/indicado
    # barra a remoção de quem participa de alguma edição.
    try:
        session.execute(delete(Pessoa).where(Pessoa.id == pessoa_id))
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Esta pessoa participa de uma edição. Tire-a dos votantes e indicados antes.",
        ) from None


# --- Categorias e indicados -------------------------------------------------


class IndicadoIn(BaseModel):
    """Uma pessoa do cadastro (pessoa_id) ou algo que não é pessoa (nome)."""

    pessoa_id: int | None = None
    nome: Nome | None = None

    @model_validator(mode="after")
    def _um_dos_dois(self) -> IndicadoIn:
        if (self.pessoa_id is None) == (self.nome is None):
            raise ValueError("Informe pessoa_id ou nome, não os dois.")
        return self


def _novo_indicado(session: Session, body: IndicadoIn) -> Indicado:
    if body.pessoa_id is None:
        return Indicado(nome=body.nome.strip())
    pessoa = _get(session, Pessoa, body.pessoa_id, "Pessoa")
    # pessoa_id (não a relação) evita autoflush de indicado ainda fora da sessão.
    return Indicado(nome=pessoa.nome, pessoa_id=pessoa.id)


class CategoriaIn(BaseModel):
    """Três tipos: todo o grupo (grupo), indicados escolhidos, ou resposta escrita."""

    nome: Nome
    grupo: bool = False
    texto_livre: bool = False
    indicados: list[IndicadoIn] = []


def _indicados_do_grupo(session: Session, edicao_id: int) -> list[Indicado]:
    votantes = session.scalars(
        select(Votante)
        .join(Pessoa)
        .where(Votante.edicao_id == edicao_id)
        .options(selectinload(Votante.pessoa))
        .order_by(Pessoa.nome)
    )
    return [Indicado(nome=v.pessoa.nome, pessoa_id=v.pessoa_id) for v in votantes]


def _categorias_do_grupo(session: Session, edicao_id: int) -> list[Categoria]:
    return list(
        session.scalars(
            select(Categoria).where(Categoria.edicao_id == edicao_id, Categoria.grupo)
        )
    )


@router.post("/edicoes/{edicao_id}/categorias", status_code=201)
def criar_categoria(
    edicao_id: int, body: CategoriaIn, session: SessionDep
) -> CategoriaOut:
    _get(session, Edicao, edicao_id, "Edição")
    if body.grupo and body.texto_livre:
        raise HTTPException(422, "Escolha um tipo: todo o grupo ou resposta escrita.")
    if (body.texto_livre or body.grupo) and body.indicados:
        raise HTTPException(
            422, "Este tipo de categoria não recebe indicados escolhidos."
        )
    indicados = (
        _indicados_do_grupo(session, edicao_id)
        if body.grupo
        else [_novo_indicado(session, i) for i in body.indicados]
    )
    # Nova categoria entra no fim da fila.
    ordem = session.scalar(
        select(func.coalesce(func.max(Categoria.ordem), 0)).where(
            Categoria.edicao_id == edicao_id
        )
    )
    categoria = Categoria(
        edicao_id=edicao_id,
        ordem=ordem + 1,
        nome=body.nome.strip(),
        grupo=body.grupo,
        texto_livre=body.texto_livre,
        indicados=indicados,
    )
    session.add(categoria)
    _commit(session, f"Já existe a categoria “{categoria.nome}” nesta edição.")
    session.refresh(categoria)
    return _categoria_out(categoria)


class OrdemIn(BaseModel):
    categorias: list[int]


@router.put("/edicoes/{edicao_id}/ordem")
def ordenar_categorias(edicao_id: int, body: OrdemIn, session: SessionDep) -> None:
    """Ordem da cédula e da revelação; o Ballon D'or fica sempre por último."""
    _get(session, Edicao, edicao_id, "Edição")
    categorias = {
        c.id: c
        for c in session.scalars(
            select(Categoria).where(
                Categoria.edicao_id == edicao_id, Categoria.ballon_dor.is_(False)
            )
        )
    }
    ids = body.categorias
    if len(ids) != len(set(ids)) or set(ids) != categorias.keys():
        raise HTTPException(422, "Envie todas as categorias da edição, uma vez cada.")
    for ordem, cid in enumerate(ids, 1):
        categorias[cid].ordem = ordem
    session.commit()


class CategoriaPatch(BaseModel):
    nome: Nome | None = None
    estado: Literal["nao_aberta", "aberta", "fechada"] | None = None


@router.patch("/categorias/{categoria_id}")
def alterar_categoria(
    categoria_id: int, body: CategoriaPatch, session: SessionDep
) -> CategoriaOut:
    categoria = _get(session, Categoria, categoria_id, "Categoria")
    if categoria.ballon_dor:
        raise HTTPException(
            422, "O Ballon D'or é apurado pelas vitórias, não por votos."
        )
    if body.nome is not None:
        categoria.nome = body.nome.strip()
    if body.estado is not None:
        categoria.estado = body.estado
    _commit(session, f"Já existe a categoria “{categoria.nome}” nesta edição.")
    return _categoria_out(categoria)


def _tem_votos(session: Session, *cond) -> bool:
    return bool(session.scalar(select(exists().where(*cond))))


@router.delete("/categorias/{categoria_id}", status_code=204)
def apagar_categoria(categoria_id: int, session: SessionDep) -> None:
    categoria = _get(session, Categoria, categoria_id, "Categoria")
    if categoria.ballon_dor:
        raise HTTPException(422, "O Ballon D'or faz parte de toda edição.")
    if _tem_votos(session, Voto.categoria_id == categoria_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "A categoria já tem votos.")
    for indicado in categoria.indicados:
        session.delete(indicado)
    session.delete(categoria)
    session.commit()


@router.post("/categorias/{categoria_id}/indicados", status_code=201)
def adicionar_indicado(
    categoria_id: int, body: IndicadoIn, session: SessionDep
) -> IndicadoOut:
    categoria = _get(session, Categoria, categoria_id, "Categoria")
    if categoria.texto_livre or categoria.ballon_dor or categoria.grupo:
        raise HTTPException(422, "Esta categoria não recebe indicados escolhidos.")
    indicado = _novo_indicado(session, body)
    categoria.indicados.append(indicado)
    session.commit()
    return IndicadoOut(id=indicado.id, nome=indicado.nome, pessoa_id=indicado.pessoa_id)


@router.delete("/indicados/{indicado_id}", status_code=204)
def apagar_indicado(indicado_id: int, session: SessionDep) -> None:
    indicado = _get(session, Indicado, indicado_id, "Indicado")
    if indicado.categoria.grupo:
        raise HTTPException(
            422, "Nesta categoria os indicados são os votantes da edição."
        )
    if _tem_votos(session, Voto.indicado_id == indicado_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "O indicado já tem votos.")
    session.delete(indicado)
    session.commit()


# --- Votantes e links -------------------------------------------------------


class VotanteIn(BaseModel):
    pessoa_id: int


@router.post("/edicoes/{edicao_id}/votantes", status_code=201)
def adicionar_votante(
    edicao_id: int, body: VotanteIn, session: SessionDep
) -> VotanteOut:
    _get(session, Edicao, edicao_id, "Edição")
    pessoa = _get(session, Pessoa, body.pessoa_id, "Pessoa")
    # Consultas antes do add: um votante duplicado só estoura no _commit, como 409.
    categorias = _categorias_do_grupo(session, edicao_id)
    votante = Votante(edicao_id=edicao_id, pessoa_id=pessoa.id)
    session.add(votante)
    session.add_all(
        Indicado(categoria_id=c.id, nome=pessoa.nome, pessoa_id=pessoa.id)
        for c in categorias
    )
    _commit(session, "Essa pessoa já vota nesta edição.")
    return _votante_out(votante)


@router.delete("/votantes/{votante_id}", status_code=204)
def remover_votante(votante_id: int, session: SessionDep) -> None:
    votante = _get(session, Votante, votante_id, "Votante")
    if votante.token_hash is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este amigo já recebeu o link.")
    indicacoes = session.scalars(
        select(Indicado)
        .join(Categoria)
        .where(
            Categoria.edicao_id == votante.edicao_id,
            Categoria.grupo,
            Indicado.pessoa_id == votante.pessoa_id,
        )
    ).all()
    if indicacoes and _tem_votos(
        session, Voto.indicado_id.in_([i.id for i in indicacoes])
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "Este amigo já recebeu votos.")
    for indicado in indicacoes:
        session.delete(indicado)
    session.delete(votante)
    session.commit()


@router.post("/edicoes/{edicao_id}/links")
def gerar_links(edicao_id: int, session: SessionDep) -> list[Link]:
    """Gera links só para quem ainda não tem; os tokens aparecem uma única vez (R9)."""
    _get(session, Edicao, edicao_id, "Edição")
    sem_link = session.scalars(
        select(Votante)
        .where(Votante.edicao_id == edicao_id, Votante.token_hash.is_(None))
        .options(selectinload(Votante.pessoa))
    ).all()
    links = []
    for votante in sem_link:
        token = novo_token()
        votante.token_hash = hash_token(token)
        links.append(Link(votante_id=votante.id, nome=votante.pessoa.nome, token=token))
    session.commit()
    return links


@router.post("/votantes/{votante_id}/reemitir")
def reemitir_link(votante_id: int, session: SessionDep) -> Link:
    """Novo link para o amigo; o antigo para de valer e os votos passam para o novo (R7)."""
    votante = _get(session, Votante, votante_id, "Votante")
    token = novo_token()
    antigo, votante.token_hash = votante.token_hash, hash_token(token)
    if antigo is not None:
        for tabela in (Voto, VotoDesempate):
            session.execute(
                update(tabela)
                .where(tabela.token_hash == antigo)
                .values(token_hash=votante.token_hash)
            )
    session.commit()
    return Link(votante_id=votante.id, nome=votante.pessoa.nome, token=token)
