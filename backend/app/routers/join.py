"""Вход ученика по приглашению учителя (истории 6.14, 6.15).

Ученик может присоединиться к группе двумя способами:
- по ссылке ``/join/{token}`` (токен 12 символов);
- по коду приглашения ``code`` (6 символов), который учитель диктует в классе.

В обоих случаях ученик выбирает номер в журнале из списка свободных.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import Invitation, User
from app.schemas import (
    FreeNumbersOut,
    JoinByCodeIn,
    JoinByTokenIn,
    SessionOut,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/join", tags=["join"])

MAX_JOURNAL_NUMBER = 30


async def _get_active_invitation_by_token(
    db: AsyncSession, token: str
) -> Invitation:
    """Ищет приглашение по токену и проверяет, что оно активно."""
    inv = (
        await db.execute(select(Invitation).where(Invitation.token == token))
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=404, detail="Приглашение не найдено")
    if not inv.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Приглашение закрыто. Обратитесь к учителю",
        )
    return inv


async def _get_active_invitation_by_code(
    db: AsyncSession, code: str
) -> Invitation:
    """Ищет приглашение по коду (6 символов) и проверяет, что оно активно."""
    normalized = code.strip().upper()
    inv = (
        await db.execute(select(Invitation).where(Invitation.code == normalized))
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=404, detail="Код приглашения не найден")
    if not inv.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Приглашение закрыто. Обратитесь к учителю",
        )
    return inv


async def _free_numbers(db: AsyncSession, invitation_id: int) -> list[int]:
    """Свободные номера в приглашении (1..MAX_JOURNAL_NUMBER минус занятые)."""
    used_rows = (
        await db.execute(
            select(User.journal_number).where(
                User.invitation_id == invitation_id,
                User.journal_number.is_not(None),
            )
        )
    ).scalars().all()
    used = {int(n) for n in used_rows if n is not None}
    return [n for n in range(1, MAX_JOURNAL_NUMBER + 1) if n not in used]


async def _attach_student(
    db: AsyncSession,
    user: User,
    inv: Invitation,
    journal_number: int,
) -> None:
    """Привязывает ученика к приглашению и номеру.

    Проверки:
    - номер свободен в этом приглашении;
    - ученик не в другом приглашении (перепривязку делает учитель).
    """
    # Ученик уже в этом приглашении — идемпотентно возвращаем его номер
    if user.invitation_id == inv.id and user.journal_number is not None:
        return

    # Ученик в другом приглашении — перепривязку делает учитель
    if user.invitation_id is not None and user.invitation_id != inv.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Вы уже в группе другого учителя. "
                "Обратитесь к учителю, чтобы он добавил вас в свою группу"
            ),
        )

    # Номер занят?
    existing = (
        await db.execute(
            select(User).where(
                User.invitation_id == inv.id,
                User.journal_number == journal_number,
                User.id != user.id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Этот номер уже занят. Выберите другой номер из списка",
        )

    user.invitation_id = inv.id
    user.journal_number = journal_number
    # Это вход самого ученика, а не добавление учителем — сбрасываем пометку
    user.added_by_teacher_at = None
    user.journal_released_at = None
    user.journal_released_by = None
    await db.commit()
    await db.refresh(user)


def _build_session_out(user: User, inv: Invitation) -> SessionOut:
    """Собирает SessionOut с данными приглашения."""
    return SessionOut(
        session_code=user.session_code,
        current_point=user.current_point,
        is_completed=user.is_completed,
        invitation_name=inv.name,
        journal_number=user.journal_number,
    )


# ===========================================================================
# ВАЖНО: Сначала идут статические маршруты (/by-code),
# чтобы FastAPI не путал их с динамическими (/{token})
# ===========================================================================

@router.get("/by-code/{code}/free-numbers", response_model=FreeNumbersOut)
async def free_numbers_by_code(
    code: str,
    db: AsyncSession = Depends(get_db),
) -> FreeNumbersOut:
    """Свободные номера для приглашения по коду (история 6.15)."""
    inv = await _get_active_invitation_by_code(db, code)
    numbers = await _free_numbers(db, inv.id)
    return FreeNumbersOut(free_numbers=numbers, total=len(numbers))


@router.post("/by-code", response_model=SessionOut)
async def join_by_code(
    payload: JoinByCodeIn,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> SessionOut:
    """Вход ученика по коду приглашения (история 6.15)."""
    inv = await _get_active_invitation_by_code(db, payload.code)

    settings = get_settings()
    code = request.cookies.get(settings.cookie_name)
    user: User | None = None
    if code:
        user = (
            await db.execute(select(User).where(User.session_code == code))
        ).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Сессия не найдена. Начните экскурсию заново",
        )

    await _attach_student(db, user, inv, payload.journal_number)

    user.last_seen_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(user)

    response.set_cookie(
        settings.cookie_name,
        user.session_code,
        max_age=settings.session_lifetime_days * 24 * 3600,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    logger.info(
        "Ученик %s присоединился к приглашению %s по коду под номером %s",
        user.session_code,
        inv.token,
        user.journal_number,
    )
    return _build_session_out(user, inv)


# ===========================================================================
# Динамические маршруты (должны идти строго после статических)
# ===========================================================================

@router.get("/{token}/free-numbers", response_model=FreeNumbersOut)
async def free_numbers_by_token(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> FreeNumbersOut:
    """Свободные номера для приглашения по токену (история 6.14)."""
    inv = await _get_active_invitation_by_token(db, token)
    numbers = await _free_numbers(db, inv.id)
    return FreeNumbersOut(free_numbers=numbers, total=len(numbers))


@router.post("/{token}", response_model=SessionOut)
async def join_by_token(
    token: str,
    payload: JoinByTokenIn,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> SessionOut:
    """Вход ученика по ссылке-приглашению (история 6.14).

    Ученик выбирает номер из списка свободных. Если номер занят —
    409. Если ученик уже в этом приглашении — возвращаем его сессию.
    """
    inv = await _get_active_invitation_by_token(db, token)

    settings = get_settings()
    code = request.cookies.get(settings.cookie_name)
    user: User | None = None
    if code:
        user = (
            await db.execute(select(User).where(User.session_code == code))
        ).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Сессия не найдена. Начните экскурсию заново",
        )

    await _attach_student(db, user, inv, payload.journal_number)

    user.last_seen_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(user)

    response.set_cookie(
        settings.cookie_name,
        user.session_code,
        max_age=settings.session_lifetime_days * 24 * 3600,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    logger.info(
        "Ученик %s присоединился к приглашению %s под номером %s",
        user.session_code,
        inv.token,
        user.journal_number,
    )
    return _build_session_out(user, inv)