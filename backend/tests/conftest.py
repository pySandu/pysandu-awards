import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from backend.db import engine


@pytest.fixture(scope="session")
def migrated() -> None:
    if not os.environ.get("DATABASE_URL"):
        pytest.skip("DATABASE_URL não definida")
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
