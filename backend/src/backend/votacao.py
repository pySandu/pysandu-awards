import hashlib
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.db import get_session
from backend.models import (
    Categoria,
    Desempate,
    Edicao,
    Indicado,
    Votante,
    Voto,
    VotoDesempate,
)

# O token vai no header, nunca na URL, para não aparecer em logs de acesso (R6).
router = APIRouter(prefix="/cedula", tags=["votação"])
bearer = HTTPBearer(auto_error=False)

TEXTO_MAX = 280
TOP = 3


def novo_token() -> str:
    return secrets.token_urlsafe(24)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


SessionDep = Annotated[Session, Depends(get_session)]


def votante_do_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: SessionDep,
) -> Votante:
    votante = None
    if credentials and credentials.credentials:
        votante = session.scalar(
            select(Votante).where(
                Votante.token_hash == hash_token(credentials.credentials)
            )
        )
    # Edição encerrada: o link para de valer, sem apagar nada (R18).
    if votante is None or votante.edicao.encerrada_em is not None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Este link de votação não vale mais. Peça um novo ao host.",
        )
    return votante


VotanteDep = Annotated[Votante, Depends(votante_do_token)]


class IndicadoCedula(BaseModel):
    id: int
    nome: str


class VotoOut(BaseModel):
    # Top 3 em ordem: o primeiro vale 3 pontos, o segundo 2, o terceiro 1.
    indicados: list[int] = []
    texto: str | None = None


class CategoriaCedula(BaseModel):
    id: int
    nome: str
    texto_livre: bool
    indicados: list[IndicadoCedula]
    voto: VotoOut | None


class DesempateCedula(BaseModel):
    categoria: str
    indicados: list[IndicadoCedula]
    voto: int | None


class Cedula(BaseModel):
    ano: int
    nome: str
    categorias: list[CategoriaCedula]
    desempate: DesempateCedula | None = None


def _desempate_aberto(session: Session, votante: Votante) -> Desempate | None:
    return session.scalars(
        select(Desempate)
        .join(Categoria, Categoria.id == Desempate.categoria_id)
        .where(Categoria.edicao_id == votante.edicao_id, Desempate.fechado_em.is_(None))
    ).first()


def _opcoes_do_desempate(
    session: Session, d: Desempate, votante: Votante
) -> list[Indicado]:
    # Só os empatados, e o empatado não vê a si mesmo (R3, R5).
    return [
        i
        for i in session.scalars(
            select(Indicado).where(Indicado.id.in_(d.empatados)).order_by(Indicado.nome)
        )
        if i.pessoa_id is None or i.pessoa_id != votante.pessoa_id
    ]


def _desempate_cedula(session: Session, votante: Votante) -> DesempateCedula | None:
    d = _desempate_aberto(session, votante)
    if d is None:
        return None
    return DesempateCedula(
        categoria=session.get_one(Categoria, d.categoria_id).nome,
        indicados=[
            IndicadoCedula(id=i.id, nome=i.nome)
            for i in _opcoes_do_desempate(session, d, votante)
        ],
        voto=session.scalar(
            select(VotoDesempate.indicado_id).where(
                VotoDesempate.desempate_id == d.id,
                VotoDesempate.token_hash == votante.token_hash,
            )
        ),
    )


@router.get("")
def cedula(votante: VotanteDep, session: SessionDep) -> Cedula:
    categorias = session.scalars(
        select(Categoria)
        .where(
            Categoria.edicao_id == votante.edicao_id,
            Categoria.estado == "aberta",
            Categoria.ballon_dor.is_(False),
        )
        .options(selectinload(Categoria.indicados))
        .order_by(Categoria.ordem, Categoria.id)
    ).all()
    votos: dict[int, VotoOut] = {}
    for v in session.scalars(
        select(Voto).where(Voto.token_hash == votante.token_hash).order_by(Voto.posicao)
    ):
        voto = votos.setdefault(v.categoria_id, VotoOut(texto=v.texto))
        if v.indicado_id is not None:
            voto.indicados.append(v.indicado_id)
    return Cedula(
        ano=session.get_one(Edicao, votante.edicao_id).ano,
        nome=votante.pessoa.nome,
        categorias=[
            CategoriaCedula(
                id=c.id,
                nome=c.nome,
                texto_livre=c.texto_livre,
                # O amigo não aparece como opção para si mesmo (R5).
                indicados=[
                    IndicadoCedula(id=i.id, nome=i.nome)
                    for i in sorted(
                        c.indicados,
                        key=lambda i: i.nome.casefold() if c.grupo else i.id,
                    )
                    if i.pessoa_id is None or i.pessoa_id != votante.pessoa_id
                ],
                voto=votos.get(c.id),
            )
            for c in categorias
        ],
        desempate=_desempate_cedula(session, votante),
    )


class VotoIn(BaseModel):
    indicados: list[int] | None = None
    texto: str | None = None


@router.put("/votos/{categoria_id}")
def votar(
    categoria_id: int, body: VotoIn, votante: VotanteDep, session: SessionDep
) -> VotoOut:
    categoria = session.get(
        Categoria, categoria_id, options=[selectinload(Categoria.indicados)]
    )
    if (
        categoria is None
        or categoria.edicao_id != votante.edicao_id
        or categoria.ballon_dor
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria não encontrada.")
    if categoria.estado != "aberta":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"A votação de “{categoria.nome}” não está aberta.",
        )

    if categoria.texto_livre:
        texto = (body.texto or "").strip()
        if body.indicados is not None or not texto:
            raise HTTPException(422, "Escreva sua resposta para esta categoria.")
        if len(texto) > TEXTO_MAX:
            raise HTTPException(422, f"A resposta passa de {TEXTO_MAX} caracteres.")
        voto = VotoOut(texto=texto)
    else:
        voto = VotoOut(indicados=_top(categoria, body, votante))

    # Um voto por link por categoria: votar de novo substitui o anterior (R4).
    session.execute(
        delete(Voto).where(
            Voto.token_hash == votante.token_hash, Voto.categoria_id == categoria.id
        )
    )
    session.add_all(
        Voto(
            token_hash=votante.token_hash,
            categoria_id=categoria.id,
            indicado_id=indicado_id,
            texto=voto.texto,
            posicao=posicao,
        )
        for posicao, indicado_id in enumerate(voto.indicados or [None], 1)
    )
    try:
        session.commit()
    except IntegrityError:
        # Dois envios ao mesmo tempo do mesmo link: fica o primeiro.
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Seu voto mudou em outra aba. Tente de novo."
        ) from None
    return voto


def _top(categoria: Categoria, body: VotoIn, votante: Votante) -> list[int]:
    """Valida o top 3: indicados da categoria, sem repetir e sem o próprio votante."""
    ids = body.indicados or []
    validos = {i.id: i for i in categoria.indicados}
    if body.texto is not None or not ids or any(i not in validos for i in ids):
        raise HTTPException(422, "Escolha os indicados desta categoria.")
    if any(validos[i].pessoa_id == votante.pessoa_id for i in ids):
        raise HTTPException(422, "Não dá para votar em si mesmo.")
    # Com menos de 3 opções (o votante não conta), escolhe todas.
    opcoes = sum(i.pessoa_id != votante.pessoa_id for i in categoria.indicados)
    precisa = min(TOP, opcoes)
    if len(set(ids)) != len(ids) or len(ids) != precisa:
        raise HTTPException(422, f"Escolha {precisa} indicados diferentes, em ordem.")
    return ids


class VotoDesempateIn(BaseModel):
    indicado_id: int


@router.put("/desempate")
def votar_desempate(
    body: VotoDesempateIn, votante: VotanteDep, session: SessionDep
) -> VotoDesempateIn:
    d = _desempate_aberto(session, votante)
    if d is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "O desempate já foi fechado.")
    if body.indicado_id not in {
        i.id for i in _opcoes_do_desempate(session, d, votante)
    }:
        raise HTTPException(422, "Escolha um dos empatados.")
    stmt = insert(VotoDesempate).values(
        desempate_id=d.id, token_hash=votante.token_hash, indicado_id=body.indicado_id
    )
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=["desempate_id", "token_hash"],
            set_={"indicado_id": body.indicado_id},
        )
    )
    session.commit()
    return body
