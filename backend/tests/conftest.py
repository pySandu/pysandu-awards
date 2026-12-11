import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from backend.db import database_url, engine


@pytest.fixture(scope="session")
def migrated() -> None:
    if not os.environ.get("DATABASE_URL"):
        pytest.skip("DATABASE_URL não definida")
    # Os testes apagam o schema: nunca rodar contra um banco remoto (ex.: Neon).
    if make_url(database_url()).host not in ("localhost", "127.0.0.1"):
        pytest.fail("Testes só rodam com DATABASE_URL apontando para localhost")
    cfg = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    # Do zero: derruba tudo e reaplica as migrações num banco vazio.
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.fixture
def db(migrated: None):
    with engine().connect() as conn, conn.begin() as tx:
        with Session(bind=conn, join_transaction_mode="create_savepoint") as session:
            yield session
        tx.rollback()


@pytest.fixture
def api(db, monkeypatch):
    """Cliente HTTP com a sessão do teste e já autenticado como admin."""
    from fastapi.testclient import TestClient

    from backend.db import get_session
    from backend.main import app

    monkeypatch.setenv("ADMIN_PASSWORD", "senha-certa")
    monkeypatch.setenv("SESSION_SECRET", "segredo-de-teste")
    app.dependency_overrides[get_session] = lambda: db
    client = TestClient(app)
    token = client.post("/admin/login", json={"senha": "senha-certa"}).json()["token"]
    client.headers["Authorization"] = f"Bearer {token}"
    yield client
    app.dependency_overrides.clear()
