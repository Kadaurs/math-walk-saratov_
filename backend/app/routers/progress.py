"""Управление прогрессом: сброс."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import ChatMessage, Point, Progress, User
from app.schemas import ResetIn, ResetOut

router = APIRouter(prefix="/api/progress", tags=["progress"])


@router.post("/reset", response_model=ResetOut)
async def reset_progress(
    payload: ResetIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResetOut:
    """Сбрасывает прогресс пользователя (после подтверждения на клиенте)."""
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Сброс не подтверждён.")

    points = (await db.execute(select(Point).order_by(Point.order))).scalars().all()
    progress = (
        await db.execute(select(Progress).where(Progress.user_id == user.id))
    ).scalars().all()
    by_point = {p.point_id: p for p in progress}

    for pt in points:
        pr = by_point.get(pt.id)
        if pr is None:
            continue
        pr.status = "available" if pt.order == 1 else "locked"
        pr.attempts_count = 0
        pr.hints_used = False
        pr.manual_solved = False
        pr.auto_tutor_triggered = False

    user.current_point = 1
    user.is_completed = False

    await db.execute(delete(ChatMessage).where(ChatMessage.user_id == user.id))
    await db.commit()

    return ResetOut(ok=True, current_point=1, is_completed=False)


@router.post("/point/{order}/reset", response_model=ResetOut)
async def reset_single_point(
    order: int,
    payload: ResetIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResetOut:
    """Сброс прогресса конкретной точки (не влияет на остальные)."""
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Сброс не подтверждён.")
    point = (
        await db.execute(select(Point).where(Point.order == order))
    ).scalar_one_or_none()
    if point is None:
        raise HTTPException(status_code=404, detail="Точка не найдена")
    pr = (
        await db.execute(
            select(Progress).where(
                Progress.user_id == user.id, Progress.point_id == point.id
            )
        )
    ).scalar_one_or_none()
    if pr is None:
        raise HTTPException(status_code=404, detail="Прогресс точки не найден")
    pr.status = "available" if order == user.current_point else "locked"
    pr.attempts_count = 0
    pr.hints_used = False
    pr.manual_solved = False
    pr.auto_tutor_triggered = False
    await db.commit()
    return ResetOut(
        ok=True, current_point=user.current_point, is_completed=user.is_completed
    )