import os
import re
from collections.abc import Iterator
from functools import cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    # Neon/Render hand out postgres:// URLs; SQLAlchemy needs the psycopg 3 driver name.
    return re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", url)


@cache
def engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    with Session(engine()) as session:
        yield session
