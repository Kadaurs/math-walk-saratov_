"""Асинхронный движок SQLAlchemy и фабрика сессий."""
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


class Base(DeclarativeBase):
    """Базовый класс моделей."""


_settings = get_settings()
engine: AsyncEngine = create_async_engine(_settings.database_url, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncIterator[AsyncSession]:
    """Dependency-провайдер асинхронной сессии БД."""
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    """Создаёт таблицы (для прототипа; в проде — Alembic).

    Импорт ``app.models`` регистрирует все модели, включая ``SystemSettings``,
    в ``Base.metadata``, поэтому ``create_all`` создаст и её.
    """
    from app import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)