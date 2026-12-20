"""SQLAlchemy 2.0 async base. M0 registers no product tables."""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared metadata. Module orm.py files register tables from M1 onward."""


def build_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Sessions do not autobegin, so SET LOCAL is the first statement of the transaction."""

    return async_sessionmaker(engine, expire_on_commit=False, autobegin=False)
