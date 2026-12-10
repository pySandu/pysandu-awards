from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import require_admin
from backend.db import get_session
from backend.models import Edicao

# Toda rota de administração e de revelação entra neste router (R20).
router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)]
)


class EdicaoOut(BaseModel):
    id: int
    ano: int


@router.get("/sessao")
def sessao() -> dict[str, bool]:
    return {"autenticado": True}


@router.get("/edicoes")
def listar_edicoes(
    session: Annotated[Session, Depends(get_session)],
) -> list[EdicaoOut]:
    edicoes = session.scalars(select(Edicao).order_by(Edicao.ano))
    return [EdicaoOut(id=e.id, ano=e.ano) for e in edicoes]
