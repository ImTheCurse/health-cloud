"""Engine and session handling."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Annotated, Final

from fastapi import Depends
from sqlalchemy import Engine, func, select
from sqlmodel import Session, SQLModel, create_engine

# Importing the models package registers every table on SQLModel.metadata
# before create_all() runs.
import server.models  # noqa: F401
from server.config.settings import get_settings

#: Any number no other advisory lock in this database uses.
CREATE_TABLES_LOCK: Final = 7_240_001

_settings = get_settings()
_engine = create_engine(_settings.database_url, echo=_settings.sql_echo)


@contextmanager
def get_session() -> Iterator[Session]:
    """Create a short-lived SQLModel session.

    Yields:
        A session bound to the module-level ``engine``.

    Example:
        >>> with get_session() as session:
        ...     session is not None
        True
    """

    with Session(_engine) as session:
        yield session


# Depends() must receive the undecorated generator. FastAPI detects yielding
# dependencies with inspect.isgeneratorfunction(), which is False for a
# @contextmanager: depending on get_session directly injects the
# _GeneratorContextManager object instead of a Session, then fails on teardown
# with "'_GeneratorContextManager' object has no attribute 'throw'".
# @contextmanager uses functools.wraps, so __wrapped__ is that generator.
SessionDep = Annotated[Session, Depends(get_session.__wrapped__)]


def create_all(engine: Engine = _engine) -> None:
    """Create the tables that are missing, one process at a time.

    Every API worker calls this as it starts. Without the lock two of them can
    both find a table missing, and the one that creates it second fails to boot.
    The lock is released when the transaction ends.
    """
    with engine.begin() as connection:
        connection.execute(select(func.pg_advisory_xact_lock(CREATE_TABLES_LOCK)))
        SQLModel.metadata.create_all(connection)


def reset_tables(models: Sequence[type[SQLModel]]) -> None:
    """Drop the tables behind ``models`` and recreate them, empty.

    How a column changes type without migrations: ``create_all()`` only creates
    tables that are missing, so a changed table must be dropped first. Tables not
    named are left alone, with their rows.
    """
    tables = [SQLModel.metadata.tables[model.__table__.name] for model in models]  # type: ignore[attr-defined]
    SQLModel.metadata.drop_all(_engine, tables=tables)
    SQLModel.metadata.create_all(_engine, tables=tables)
