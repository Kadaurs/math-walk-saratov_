"""Результаты ученика и сводка для учителя."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Invitation, Point, Progress, User
from app.schemas import ResultsOut, TeacherPointRow

router = APIRouter(prefix="/api/results", tags=["results"])

PRIVACY_NOTE = (
    "Мы храним только код сессии, номер в журнале и прогресс по точкам. "
    "Никаких персональных данных (имя, телефон, e-mail) мы не собираем."
)


async def _build_results_out(
    db: AsyncSession, user: User, points: list[Point], progress: list[Progress]
) -> ResultsOut:
    """Собирает ResultsOut с данными группы, если ученик в приглашении."""
    by_point = {p.point_id: p for p in progress}

    rows: list[TeacherPointRow] = []
    solved_manually = 0
    solved_with_help = 0
    for pt in points:
        pr = by_point.get(pt.id)
        if pr is None:
            continue
        if pr.status == "solved":
            solved_manually += 1
        elif pr.status == "solved_with_help":
            solved_with_help += 1
        rows.append(
            TeacherPointRow(
                order=pt.order,
                title=pt.title,
                status=pr.status,
                attempts_count=pr.attempts_count,
                hints_used=pr.hints_used,
            )
        )

    invitation_name: str | None = None
    if user.invitation_id is not None:
        inv = await db.get(Invitation, user.invitation_id)
        if inv is not None:
            invitation_name = inv.name

    return ResultsOut(
        session_code=user.session_code,
        total_points=len(points),
        solved_manually=solved_manually,
        solved_with_help=solved_with_help,
        is_completed=user.is_completed,
        teacher_table=rows,
        privacy_note=PRIVACY_NOTE,
        invitation_name=invitation_name,
        journal_number=user.journal_number,
    )


@router.get("", response_model=ResultsOut)
async def get_results(
    session_code: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResultsOut:
    """Итоги текущего ученика.

    Если передан ``session_code`` и он не совпадает с текущим —
    403 «Результаты доступны только на устройстве ученика»
    (для прототипа; в MVP2 можно разрешить учителю смотреть по коду).
    """
    if session_code and session_code.strip().upper() != user.session_code:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Результаты доступны только на устройстве ученика",
        )

    points = (await db.execute(select(Point).order_by(Point.order))).scalars().all()
    progress = (
        await db.execute(select(Progress).where(Progress.user_id == user.id))
    ).scalars().all()

    return await _build_results_out(db, user, points, progress)