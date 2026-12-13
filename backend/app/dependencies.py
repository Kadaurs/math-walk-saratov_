"""Общие зависимости FastAPI."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import User


async def get_current_user(
    request: Request, db: AsyncSession = Depends(get_db)
) -> User:
    """Достаёт пользователя по cookie; 401, если сессии нет."""
    settings = get_settings()
    code = request.cookies.get(settings.cookie_name)
    if not code:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Сессия не найдена. Начните экскурсию заново.",
        )
    result = await db.execute(select(User).where(User.session_code == code))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Сессия не найдена. Начните экскурсию заново.",
        )
    return user