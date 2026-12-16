"""Создание и получение сессии ученика."""
from __future__ import annotations

import logging
import secrets
import string
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import Invitation, Point, Progress, User
from app.schemas import RestoreIn, SessionOut

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/session", tags=["session"])

_ALPHABET = string.ascii_uppercase + string.digits


def _generate_session_code() -> str:
    """8-символьный код латиницей и цифрами."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(8))


async def _ensure_progress(db: AsyncSession, user: User) -> None:
    """Гарантирует наличие записей Progress для всех 10 точек."""
    points = (await db.execute(select(Point).order_by(Point.order))).scalars().all()
    existing = (
        await db.execute(select(Progress).where(Progress.user_id == user.id))
    ).scalars().all()
    by_point = {p.point_id: p for p in existing}
    for pt in points:
        if pt.id not in by_point:
            db.add(
                Progress(
                    user_id=user.id,
                    point_id=pt.id,
                    status="available" if pt.order == user.current_point else "locked",
                )
            )
        elif pt.order == user.current_point and by_point[pt.id].status == "locked":
            by_point[pt.id].status = "available"
    await db.commit()


async def _build_session_out(db: AsyncSession, user: User) -> SessionOut:
    """Собирает SessionOut с данными приглашения, если ученик в группе."""
    invitation_name: str | None = None
    if user.invitation_id is not None:
        inv = await db.get(Invitation, user.invitation_id)
        if inv is not None:
            invitation_name = inv.name
    return SessionOut(
        session_code=user.session_code,
        current_point=user.current_point,
        is_completed=user.is_completed,
        invitation_name=invitation_name,
        journal_number=user.journal_number,
    )


@router.post("/restore", response_model=SessionOut)
async def restore_session(
    payload: RestoreIn,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> SessionOut:
    """Восстанавливает сессию по коду (история 1.5 / 6.4)."""
    code = payload.session_code.strip().upper()
    user = (
        await db.execute(select(User).where(User.session_code == code))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Код сессии не найден. Проверьте код и попробуйте снова",
        )
    user.last_seen_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(user)
    settings = get_settings()
    response.set_cookie(
        settings.cookie_name,
        user.session_code,
        max_age=settings.session_lifetime_days * 24 * 3600,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return await _build_session_out(db, user)


@router.post("", response_model=SessionOut)
async def create_or_get_session(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> SessionOut:
    """Создаёт/возвращает сессию по cookie. Код сессии — 8 символов."""
    settings = get_settings()
    code = request.cookies.get(settings.cookie_name)

    user: User | None = None
    if code:
        user = (
            await db.execute(select(User).where(User.session_code == code))
        ).scalar_one_or_none()
        if user is not None:
            user.last_seen_at = datetime.now(timezone.utc)

    if user is None:
        new_code = _generate_session_code()
        while (
            await db.execute(select(User).where(User.session_code == new_code))
        ).scalar_one_or_none() is not None:
            new_code = _generate_session_code()
        user = User(session_code=new_code, current_point=1, is_completed=False)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        logger.info("Создана сессия %s", user.session_code)

    await _ensure_progress(db, user)
    await db.refresh(user)
    response.set_cookie(
        settings.cookie_name,
        user.session_code,
        max_age=settings.session_lifetime_days * 24 * 3600,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return await _build_session_out(db, user)