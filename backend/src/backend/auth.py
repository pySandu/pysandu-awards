import hashlib
import hmac
import os
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

SESSION_TTL_SECONDS = 12 * 60 * 60  # uma noite de cerimônia

router = APIRouter(prefix="/admin", tags=["admin"])
bearer = HTTPBearer(auto_error=False)


def _secret(name: str) -> bytes | None:
    value = os.environ.get(name)
    return value.encode() if value else None


def _sign(expires_at: int, key: bytes) -> str:
    return hmac.new(key, f"admin:{expires_at}".encode(), hashlib.sha256).hexdigest()


def issue_token(now: float | None = None) -> tuple[str, int]:
    key = _secret("SESSION_SECRET")
    if key is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Sessão não configurada"
        )
    expires_at = int(now if now is not None else time.time()) + SESSION_TTL_SECONDS
    return f"{expires_at}.{_sign(expires_at, key)}", expires_at


def token_is_valid(token: str, now: float | None = None) -> bool:
    key = _secret("SESSION_SECRET")
    expires_part, _, signature = token.partition(".")
    if key is None or not expires_part.isdigit():
        return False
    expires_at = int(expires_part)
    if expires_at <= (now if now is not None else time.time()):
        return False
    return hmac.compare_digest(signature, _sign(expires_at, key))


def require_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    if credentials is None or not token_is_valid(credentials.credentials):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Acesso negado",
            headers={"WWW-Authenticate": "Bearer"},
        )


class Login(BaseModel):
    senha: str


class Sessao(BaseModel):
    token: str
    expira_em: int


@router.post("/login")
def login(body: Login) -> Sessao:
    expected = _secret("ADMIN_PASSWORD")
    # Falha fechada: sem senha configurada ninguém entra.
    if expected is None or not hmac.compare_digest(body.senha.encode(), expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Acesso negado")
    token, expires_at = issue_token()
    return Sessao(token=token, expira_em=expires_at)
