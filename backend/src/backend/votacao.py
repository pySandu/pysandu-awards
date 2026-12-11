import hashlib
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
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
    indicado_id: int | None
    texto: str | None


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
        .order_by(Categoria.id)
    ).all()
    votos = {
        v.categoria_id: v
        for v in session.scalars(
            select(Voto).where(Voto.token_hash == votante.token_hash)
        )
    }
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
                voto=VotoOut(
                    indicado_id=votos[c.id].indicado_id, texto=votos[c.id].texto
                )
                if c.id in votos
                else None,
            )
            for c in categorias
        ],
        desempate=_desempate_cedula(session, votante),
    )


class VotoIn(BaseModel):
    indicado_id: int | None = None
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

    indicado_id, texto = None, None
    if categoria.texto_livre:
        texto = (body.texto or "").strip()
        if body.indicado_id is not None or not texto:
            raise HTTPException(422, "Escreva sua resposta para esta categoria.")
        if len(texto) > TEXTO_MAX:
            raise HTTPException(422, f"A resposta passa de {TEXTO_MAX} caracteres.")
    else:
        indicado = next(
            (i for i in categoria.indicados if i.id == body.indicado_id), None
        )
        if body.texto is not None or indicado is None:
            raise HTTPException(422, "Escolha um dos indicados desta categoria.")
        if indicado.pessoa_id is not None and indicado.pessoa_id == votante.pessoa_id:
            raise HTTPException(422, "Não dá para votar em si mesmo.")
        indicado_id = indicado.id

    # Um voto por link por categoria: votar de novo substitui o anterior (R4).
    stmt = insert(Voto).values(
        token_hash=votante.token_hash,
        categoria_id=categoria.id,
        indicado_id=indicado_id,
        texto=texto,
    )
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=["token_hash", "categoria_id"],
            set_={"indicado_id": indicado_id, "texto": texto},
        )
    )
    session.commit()
    return VotoOut(indicado_id=indicado_id, texto=texto)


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
