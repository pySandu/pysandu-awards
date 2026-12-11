"""Apuração, revelação ao vivo, desempate e Ballon D'or (M3).

A apuração só roda aqui e só chega a uma tela no passo em que o co-host a revela
(R2). O resultado revelado é gravado em `resultado` e nunca recalculado (R16).
"""

import asyncio
from collections.abc import AsyncIterable
from datetime import UTC, datetime
from typing import Annotated, Literal, NamedTuple

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel
from sqlalchemy import distinct, exists, func, literal, select
from sqlalchemy.orm import Session

from backend.auth import require_admin
from backend.db import engine, get_session
from backend.models import (
    Categoria,
    Desempate,
    Edicao,
    Indicado,
    Pessoa,
    Resultado,
    Voto,
    VotoDesempate,
)

publico = APIRouter(tags=["cerimônia"])
controle = APIRouter(
    prefix="/admin", tags=["cerimônia"], dependencies=[Depends(require_admin)]
)
SessionDep = Annotated[Session, Depends(get_session)]
Passo = Literal["categoria", "indicados", "empate", "vencedor"]
FINALISTAS = 3


# --- Apuração ---------------------------------------------------------------


class Posicao(NamedTuple):
    # indicado_id na categoria comum; pessoa_id no Ballon D'or.
    id: int
    nome: str
    # Pontos do top 3 (3/2/1); no Ballon D'or, categorias vencidas.
    n: int
    # Desempate em pontos: quem teve mais votos em 1º lugar.
    primeiros: int = 0

    @property
    def placar(self) -> tuple[int, int]:
        return self.n, self.primeiros


def _ranking(session: Session, cat: Categoria) -> list[Posicao]:
    """Mais pontos primeiro; no Ballon D'or, quem venceu mais categorias (R13)."""
    if cat.ballon_dor:
        # Só indicado-pessoa concorre; prêmio dividido conta uma vitória para cada.
        n = func.count(distinct(Resultado.categoria_id))
        stmt = (
            select(Pessoa.id, Pessoa.nome, n)
            .join(Indicado, Indicado.pessoa_id == Pessoa.id)
            .join(Resultado, Resultado.indicado_id == Indicado.id)
            .join(Categoria, Categoria.id == Resultado.categoria_id)
            .where(
                Categoria.edicao_id == cat.edicao_id, Categoria.ballon_dor.is_(False)
            )
            .group_by(Pessoa.id)
        )
        primeiros = literal(0)
    else:
        n = func.sum(4 - Voto.posicao)
        primeiros = func.count().filter(Voto.posicao == 1)
        stmt = (
            select(Indicado.id, Indicado.nome, n)
            .join(Voto, Voto.indicado_id == Indicado.id)
            .where(Indicado.categoria_id == cat.id)
            .group_by(Indicado.id)
        )
    stmt = stmt.add_columns(primeiros).order_by(
        n.desc(), primeiros.desc(), stmt.selected_columns[1]
    )
    return [Posicao(*r) for r in session.execute(stmt)]


def _topo(ranking: list[Posicao]) -> list[Posicao]:
    return [p for p in ranking if p.placar == ranking[0].placar]


def _finalistas(ranking: list[Posicao]) -> list[str]:
    """Os 3 mais pontuados em ordem alfabética; empate no 3º lugar amplia a lista."""
    if not ranking:
        return []
    corte = ranking[min(FINALISTAS, len(ranking)) - 1].placar
    return sorted((p.nome for p in ranking if p.placar >= corte), key=str.casefold)


def _revelada(session: Session, cat_id: int) -> bool:
    return bool(
        session.scalar(select(exists().where(Resultado.categoria_id == cat_id)))
    )


def _pendentes(session: Session, edicao_id: int) -> list[Categoria]:
    """Categorias com voto ainda não reveladas; sem voto não há o que revelar."""
    return list(
        session.scalars(
            select(Categoria)
            .where(
                Categoria.edicao_id == edicao_id,
                Categoria.ballon_dor.is_(False),
                ~exists().where(Resultado.categoria_id == Categoria.id),
                exists().where(Voto.categoria_id == Categoria.id),
            )
            .order_by(Categoria.ordem, Categoria.id)
        )
    )


def _ballon(session: Session, edicao_id: int) -> Categoria:
    return session.scalars(
        select(Categoria).where(Categoria.edicao_id == edicao_id, Categoria.ballon_dor)
    ).one()


# --- O que o telão mostra (público) -----------------------------------------


class Vencedor(BaseModel):
    nome: str
    # Só no Ballon D'or: quantas categorias a pessoa venceu.
    vitorias: int | None = None


class Fatia(BaseModel):
    nome: str
    # Percentual dos pontos da categoria, arredondado.
    pct: int


class Tela(BaseModel):
    ano: int | None = None
    passo: Passo | None = None
    categoria: str | None = None
    ballon_dor: bool = False
    indicados: list[str] = []
    empatados: list[str] = []
    vencedores: list[Vencedor] = []
    # Top 3 com o percentual dos pontos; só no passo do vencedor, nunca antes (R2).
    podio: list[Fatia] = []


def _edicao_ao_vivo(session: Session) -> Edicao | None:
    return session.scalars(
        select(Edicao).where(Edicao.encerrada_em.is_(None)).order_by(Edicao.ano.desc())
    ).first()


def _desempate(session: Session, cat_id: int) -> Desempate | None:
    return session.scalars(
        select(Desempate).where(Desempate.categoria_id == cat_id)
    ).first()


def _nomes_dos_indicados(session: Session, ids: list[int]) -> list[str]:
    nomes = session.scalars(select(Indicado.nome).where(Indicado.id.in_(ids)))
    return sorted(nomes, key=str.casefold)


def _tela(session: Session, edicao: Edicao | None) -> Tela:
    if edicao is None or edicao.revelando_id is None:
        return Tela(ano=edicao.ano if edicao else None)
    cat = session.get_one(Categoria, edicao.revelando_id)
    tela = Tela(
        ano=edicao.ano,
        passo=edicao.passo,
        categoria=cat.nome,
        ballon_dor=cat.ballon_dor,
    )
    if edicao.passo == "categoria" or cat.texto_livre:
        pass
    elif cat.grupo or cat.ballon_dor:
        tela.indicados = _finalistas(_ranking(session, cat))
    else:
        tela.indicados = sorted((i.nome for i in cat.indicados), key=str.casefold)
    if edicao.passo == "empate":
        tela.empatados = _nomes_dos_indicados(
            session, _desempate(session, cat.id).empatados
        )
    if edicao.passo == "vencedor":
        rows = session.execute(
            select(Resultado.texto, Indicado.nome, Resultado.votos)
            .outerjoin(Indicado, Indicado.id == Resultado.indicado_id)
            .where(Resultado.categoria_id == cat.id)
            .order_by(Resultado.id)
        )
        tela.vencedores = [
            Vencedor(nome=texto or nome, vitorias=votos if cat.ballon_dor else None)
            for texto, nome, votos in rows
        ]
        if not (cat.texto_livre or cat.ballon_dor):
            ranking = _ranking(session, cat)
            total = sum(p.n for p in ranking)
            # Meio ponto sobe (12,5% → 13%), como se arredonda à mão.
            tela.podio = [
                Fatia(nome=p.nome, pct=(200 * p.n + total) // (2 * total))
                for p in ranking[:3]
            ]
    return tela


@publico.get("/ao-vivo")
def ao_vivo(session: SessionDep) -> Tela:
    return _tela(session, _edicao_ao_vivo(session))


def _tela_atual() -> Tela:
    # Sessão curta por leitura: não prende conexão do pool a noite toda.
    with Session(engine()) as session:
        return _tela(session, _edicao_ao_vivo(session))


@publico.get("/ao-vivo/eventos", response_class=EventSourceResponse)
async def eventos(request: Request) -> AsyncIterable[ServerSentEvent]:
    # O primeiro evento é o passo atual: o telão que reconecta já volta certo (R1).
    # shortcut: consulta o banco a cada segundo por telão conectado; trocar por
    # LISTEN/NOTIFY se um dia houver muitos telões.
    anterior = None
    while not await request.is_disconnected():
        tela = await run_in_threadpool(_tela_atual)
        if tela != anterior:
            yield ServerSentEvent(data=tela, retry=2000)
            anterior = tela
        await asyncio.sleep(1)


class ResultadoOut(BaseModel):
    categoria: str
    vencedores: list[Vencedor]
    revelado_em: datetime


@publico.get("/resultados")
def resultados(session: SessionDep, ano: int | None = None) -> list[ResultadoOut]:
    """Só o que já foi revelado e gravado; nunca uma nova apuração (R2, R16)."""
    edicao = (
        session.scalars(select(Edicao).where(Edicao.ano == ano)).first()
        if ano is not None
        else _edicao_ao_vivo(session)
    )
    if edicao is None:
        return []
    rows = session.execute(
        select(
            Categoria,
            Resultado.texto,
            Indicado.nome,
            Resultado.votos,
            Resultado.revelado_em,
        )
        .join(Resultado, Resultado.categoria_id == Categoria.id)
        .outerjoin(Indicado, Indicado.id == Resultado.indicado_id)
        .where(Categoria.edicao_id == edicao.id)
        .order_by(Resultado.revelado_em, Resultado.id)
    )
    saida: dict[int, ResultadoOut] = {}
    for cat, texto, nome, votos, em in rows:
        r = saida.setdefault(
            cat.id, ResultadoOut(categoria=cat.nome, vencedores=[], revelado_em=em)
        )
        r.vencedores.append(
            Vencedor(nome=texto or nome, vitorias=votos if cat.ballon_dor else None)
        )
    return list(saida.values())


# --- Comandos do co-host ----------------------------------------------------


class Pendente(BaseModel):
    id: int
    nome: str
    aberta: bool


class Controle(BaseModel):
    """Visão da Live Control UI: o mesmo que o telão, mais o progresso (R2)."""

    edicao_id: int
    revelando_id: int | None
    passo: Passo | None
    tela: Tela
    reveladas: int
    total: int
    pendentes: list[Pendente]
    ballon_id: int
    ballon_liberado: bool
    # Texto livre no passo "categoria": as respostas, sem contagem, para o host escolher.
    respostas: list[str]
    # Desempate aberto: quantos votos já chegaram, sem dizer para quem.
    votos_desempate: int | None
    # Depois de voltar: a categoria já revelada que "Avançar" mostra de novo.
    repetir: str | None = None


def _controle(session: Session, edicao: Edicao) -> Controle:
    pendentes = _pendentes(session, edicao.id)
    ballon = _ballon(session, edicao.id)
    reveladas = session.scalar(
        select(func.count(distinct(Resultado.categoria_id)))
        .join(Categoria, Categoria.id == Resultado.categoria_id)
        .where(Categoria.edicao_id == edicao.id, Categoria.ballon_dor.is_(False))
    )
    cat = session.get(Categoria, edicao.revelando_id) if edicao.revelando_id else None
    respostas, votos_desempate = [], None
    if cat and cat.texto_livre and edicao.passo == "categoria":
        respostas = sorted(
            session.scalars(
                select(Voto.texto).where(Voto.categoria_id == cat.id).distinct()
            ),
            key=str.casefold,
        )
    if cat and edicao.passo == "empate":
        votos_desempate = session.scalar(
            select(func.count(VotoDesempate.id)).where(
                VotoDesempate.desempate_id == _desempate(session, cat.id).id
            )
        )
    return Controle(
        edicao_id=edicao.id,
        revelando_id=edicao.revelando_id,
        passo=edicao.passo,
        tela=_tela(session, edicao),
        reveladas=reveladas,
        total=reveladas + len(pendentes),
        pendentes=[
            Pendente(id=c.id, nome=c.nome, aberta=c.estado == "aberta")
            for c in pendentes
        ],
        ballon_id=ballon.id,
        ballon_liberado=not pendentes and not _revelada(session, ballon.id),
        respostas=respostas,
        votos_desempate=votos_desempate,
        repetir=_repetir(session, edicao, cat),
    )


def _repetir(session: Session, edicao: Edicao, cat: Categoria | None) -> str | None:
    if edicao.passo not in (None, "vencedor") or (cat and cat.ballon_dor):
        return None
    depois = _reveladas_depois(session, edicao, cat)
    return session.get_one(Categoria, depois[0]).nome if depois else None


def _edicao_travada(session: Session, edicao_id: int) -> Edicao:
    # FOR UPDATE: dois toques em "Avançar" não pulam um passo.
    edicao = session.get(Edicao, edicao_id, with_for_update=True)
    if edicao is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Edição não encontrada.")
    return edicao


def _conflito(msg: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, msg)


@controle.get("/edicoes/{edicao_id}/revelacao")
def ver_revelacao(edicao_id: int, session: SessionDep) -> Controle:
    edicao = session.get(Edicao, edicao_id)
    if edicao is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Edição não encontrada.")
    return _controle(session, edicao)


def _iniciar(session: Session, edicao: Edicao, cat: Categoria) -> None:
    if cat.ballon_dor:
        if faltam := _pendentes(session, edicao.id):
            raise _conflito(
                "O Ballon D'or é o último. Falta revelar: "
                + ", ".join(c.nome for c in faltam)
                + "."
            )
        if not _ranking(session, cat):
            raise _conflito("Nenhuma pessoa venceu categoria; não há Ballon D'or.")
    elif not session.scalar(select(exists().where(Voto.categoria_id == cat.id))):
        raise _conflito(f"Ninguém votou em “{cat.nome}”.")
    if _revelada(session, cat.id):
        raise _conflito(f"“{cat.nome}” já foi revelada.")
    # A votação fecha antes de o telão mostrar a categoria (mesma transação).
    cat.estado = "fechada"
    edicao.revelando_id, edicao.passo = cat.id, "categoria"


def _livre(edicao: Edicao) -> None:
    if edicao.passo not in (None, "vencedor"):
        raise _conflito("Termine a revelação da categoria atual antes.")


class IniciarIn(BaseModel):
    categoria_id: int


@controle.post("/edicoes/{edicao_id}/revelacao/iniciar")
def iniciar(edicao_id: int, body: IniciarIn, session: SessionDep) -> Controle:
    edicao = _edicao_travada(session, edicao_id)
    _livre(edicao)
    cat = session.get(Categoria, body.categoria_id)
    if cat is None or cat.edicao_id != edicao.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria não encontrada.")
    _iniciar(session, edicao, cat)
    session.commit()
    return _controle(session, edicao)


def _gravar(session: Session, cat: Categoria, vencedores: list[Resultado]) -> None:
    if _revelada(session, cat.id):
        raise _conflito(f"“{cat.nome}” já foi revelada.")
    for r in vencedores:
        r.categoria_id = cat.id
    session.add_all(vencedores)


def _indicados_do_topo(
    session: Session, cat: Categoria, topo: list[Posicao]
) -> list[int]:
    if not cat.ballon_dor:
        return [p.id for p in topo]
    # O Ballon D'or não tem indicados prévios: os concorrentes viram indicados agora,
    # para o resultado e o desempate apontarem para eles.
    novos = [Indicado(categoria_id=cat.id, pessoa_id=p.id, nome=p.nome) for p in topo]
    session.add_all(novos)
    session.flush()
    return [i.id for i in novos]


def _apurar(session: Session, cat: Categoria) -> Passo:
    topo = _topo(_ranking(session, cat))
    ids = _indicados_do_topo(session, cat, topo)
    if len(topo) > 1:
        session.add(Desempate(categoria_id=cat.id, empatados=ids))
        return "empate"
    _gravar(session, cat, [Resultado(indicado_id=ids[0], votos=topo[0].n)])
    return "vencedor"


def _fechar_desempate(session: Session, cat: Categoria) -> None:
    d = _desempate(session, cat.id)
    votos = dict(
        session.execute(
            select(VotoDesempate.indicado_id, func.count())
            .where(VotoDesempate.desempate_id == d.id)
            .group_by(VotoDesempate.indicado_id)
        ).all()
    )
    maximo = max(votos.get(i, 0) for i in d.empatados)
    vencedores = [i for i in d.empatados if votos.get(i, 0) == maximo]
    if cat.ballon_dor:
        # No Ballon D'or, `votos` guarda as categorias vencidas, não o desempate.
        vitorias = {p.id: p.n for p in _ranking(session, cat)}
        pessoa = {i.id: i.pessoa_id for i in cat.indicados}
        contagem = {i: vitorias[pessoa[i]] for i in vencedores}
    else:
        contagem = dict.fromkeys(vencedores, maximo)
    # Empatou de novo: os empatados dividem o prêmio (R3).
    _gravar(
        session, cat, [Resultado(indicado_id=i, votos=n) for i, n in contagem.items()]
    )
    d.fechado_em = datetime.now(UTC)


def _revelar_textos(session: Session, cat: Categoria, textos: list[str]) -> None:
    respostas = set(
        session.scalars(select(Voto.texto).where(Voto.categoria_id == cat.id))
    )
    escolhidas = list(dict.fromkeys(textos))
    if not escolhidas or any(t not in respostas for t in escolhidas):
        raise HTTPException(422, "Escolha uma ou mais respostas enviadas pelos amigos.")
    _gravar(session, cat, [Resultado(texto=t) for t in escolhidas])


def _proxima(session: Session, edicao: Edicao) -> Categoria:
    if pendentes := _pendentes(session, edicao.id):
        return pendentes[0]
    return _ballon(session, edicao.id)


def _reveladas(session: Session, edicao_id: int) -> list[int]:
    """Categorias já reveladas, na ordem em que foram reveladas."""
    return list(
        session.scalars(
            select(Resultado.categoria_id)
            .join(Categoria, Categoria.id == Resultado.categoria_id)
            .where(Categoria.edicao_id == edicao_id)
            .group_by(Resultado.categoria_id)
            .order_by(func.min(Resultado.id))
        )
    )


def _reveladas_depois(
    session: Session, edicao: Edicao, cat: Categoria | None
) -> list[int]:
    """Já reveladas depois da que está no telão (todas, se o telão está no começo)."""
    reveladas = _reveladas(session, edicao.id)
    return reveladas[reveladas.index(cat.id) + 1 :] if cat else reveladas


def _seguinte(session: Session, edicao: Edicao, cat: Categoria | None) -> None:
    """Depois de voltar, repete as categorias já reveladas antes de abrir uma nova."""
    if depois := _reveladas_depois(session, edicao, cat):
        # Repetição: só a tela anda; a apuração gravada não muda (R16).
        edicao.revelando_id, edicao.passo = depois[0], "categoria"
    else:
        _iniciar(session, edicao, _proxima(session, edicao))


class AvancarIn(BaseModel):
    # O passo que o co-host está vendo; se já mudou, o comando é recusado.
    revelando_id: int | None
    passo: Passo | None
    textos: list[str] = []


@controle.post("/edicoes/{edicao_id}/revelacao/avancar")
def avancar(edicao_id: int, body: AvancarIn, session: SessionDep) -> Controle:
    edicao = _edicao_travada(session, edicao_id)
    if (edicao.revelando_id, edicao.passo) != (body.revelando_id, body.passo):
        raise _conflito("A revelação já tinha avançado. A tela foi atualizada.")
    cat = session.get(Categoria, edicao.revelando_id) if edicao.revelando_id else None
    match edicao.passo:
        case None | "vencedor":
            # Depois do Ballon D'or o telão fica nele: é o encerramento (R14).
            if not (cat and cat.ballon_dor):
                _seguinte(session, edicao, cat)
        case "categoria" if cat.texto_livre:
            if not _revelada(session, cat.id):
                _revelar_textos(session, cat, body.textos)
            edicao.passo = "vencedor"
        case "categoria":
            edicao.passo = "indicados"
        case "indicados":
            d = _desempate(session, cat.id)
            if d and d.fechado_em is None:
                edicao.passo = "empate"
            elif _revelada(session, cat.id):
                edicao.passo = "vencedor"
            else:
                edicao.passo = _apurar(session, cat)
        case "empate":
            _fechar_desempate(session, cat)
            edicao.passo = "vencedor"
    session.commit()
    return _controle(session, edicao)


class VoltarIn(BaseModel):
    revelando_id: int | None
    passo: Passo | None


@controle.post("/edicoes/{edicao_id}/revelacao/voltar")
def voltar(edicao_id: int, body: VoltarIn, session: SessionDep) -> Controle:
    """Volta a tela um passo; votos, desempate e resultado gravado ficam como estão."""
    edicao = _edicao_travada(session, edicao_id)
    if (edicao.revelando_id, edicao.passo) != (body.revelando_id, body.passo):
        raise _conflito("A revelação já tinha mudado. A tela foi atualizada.")
    cat = session.get(Categoria, edicao.revelando_id) if edicao.revelando_id else None
    match edicao.passo:
        case None:
            raise _conflito("O telão já está no começo.")
        case "vencedor" if cat.texto_livre:
            edicao.passo = "categoria"
        case "vencedor" | "empate":
            # Desempate fechado não reabre: volta direto para os indicados.
            edicao.passo = "indicados"
        case "indicados":
            edicao.passo = "categoria"
        case "categoria":
            reveladas = _reveladas(session, edicao.id)
            antes = (
                reveladas[: reveladas.index(cat.id)]
                if cat.id in reveladas
                else reveladas
            )
            edicao.revelando_id, edicao.passo = (
                (antes[-1], "vencedor") if antes else (None, None)
            )
    session.commit()
    return _controle(session, edicao)
