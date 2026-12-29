"""One database connection pool, shared by every module."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import Settings, get_settings
from app.core.errors import ApiError


class Base(DeclarativeBase):
    """Parent of every table. Import new models in migrations/env.py too."""


@lru_cache
def get_engine(url: str) -> Engine:
    # pool_pre_ping: replaces connections that died, for example after MySQL restarted.
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


def get_session(settings: Annotated[Settings, Depends(get_settings)]) -> Iterator[Session]:
    if settings.database_url is None:
        raise ApiError(503, "DATABASE_NOT_CONFIGURED", "Set DATABASE_URL in .env")
    with Session(get_engine(settings.database_url.get_secret_value())) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
