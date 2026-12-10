import hashlib
import secrets

import pytest
from fastapi.testclient import TestClient

from backend import auth
from backend.db import get_session
from backend.main import app
from backend.models import Edicao

client = TestClient(app)


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "senha-certa")
    monkeypatch.setenv("SESSION_SECRET", "segredo-de-teste")


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


# Admin UI e Live Control UI usam a mesma API protegida.
@pytest.mark.parametrize(
    "headers", [{}, _bearer("")], ids=["nenhuma senha", "token vazio"]
)
def test_sem_senha_acesso_negado(headers):
    r = client.get("/admin/edicoes", headers=headers)
    assert r.status_code == 401
    assert "ano" not in r.text


def test_senha_errada_acesso_negado():
    assert client.post("/admin/login", json={"senha": "errada"}).status_code == 401
    assert client.post("/admin/login", json={"senha": ""}).status_code == 401


def test_sem_admin_password_ninguem_entra(monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD")
    assert client.post("/admin/login", json={"senha": ""}).status_code == 401


def test_link_de_amigo_nao_da_acesso():
    token_voto = secrets.token_urlsafe(32)
    for t in (token_voto, hashlib.sha256(token_voto.encode()).hexdigest()):
        assert client.get("/admin/edicoes", headers=_bearer(t)).status_code == 401


def test_token_adulterado_ou_expirado_negado():
    token, expira = auth.issue_token(now=0)
    assert not auth.token_is_valid(token)  # expirou em 1970
    token, expira = auth.issue_token()
    forjado = f"{expira + 999}.{token.split('.')[1]}"
    assert client.get("/admin/sessao", headers=_bearer(forjado)).status_code == 401


def test_trocar_session_secret_invalida_sessoes(monkeypatch):
    token, _ = auth.issue_token()
    monkeypatch.setenv("SESSION_SECRET", "outro")
    assert not auth.token_is_valid(token)


def test_login_correto_libera_dados(db):
    db.add(Edicao(ano=2026))
    db.flush()
    app.dependency_overrides[get_session] = lambda: db
    try:
        r = client.post("/admin/login", json={"senha": "senha-certa"})
        assert r.status_code == 200
        r = client.get("/admin/edicoes", headers=_bearer(r.json()["token"]))
        assert r.status_code == 200
        assert [e["ano"] for e in r.json()] == [2026]
    finally:
        app.dependency_overrides.clear()
