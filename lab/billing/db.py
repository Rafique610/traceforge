"""Engine and per-request session."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from billing.models import Base
from billing.settings import get_settings


@lru_cache
def _factory() -> sessionmaker[Session]:
    engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with _factory()() as session:
        yield session
