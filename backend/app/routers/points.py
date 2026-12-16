"""Список точек и детали точки."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Point, Progress, User
from app.schemas import PointBrief, PointDetailOut, PointsListOut

router = APIRouter(prefix="/api/points", tags=["points"])


async def _progress_map(db: AsyncSession, user_id: int) -> dict[int, Progress]:
    """Прогресс пользователя, сгруппированный по point_id."""
    rows = (
        await db.execute(select(Progress).where(Progress.user_id == user_id))
    ).scalars().all()
    return {r.point_id: r for r in rows}


@router.get("", response_model=PointsListOut)
async def list_points(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> PointsListOut:
    """Список 10 точек с прогрессом (без правильных ответов)."""
    points = (await db.execute(select(Point).order_by(Point.order))).scalars().all()
    progress = await _progress_map(db, user.id)
    briefs: list[PointBrief] = []
    for pt in points:
        pr = progress.get(pt.id)
        status_value = pr.status if pr else "locked"
        briefs.append(
            PointBrief(
                order=pt.order,
                title=pt.title,
                lat=pt.lat,
                lon=pt.lon,
                status=status_value,  # type: ignore[arg-type]
            )
        )
    return PointsListOut(
        points=briefs,
        current_point=user.current_point,
        is_completed=user.is_completed,
    )


@router.get("/{order}", response_model=PointDetailOut)
async def get_point(
    order: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PointDetailOut:
    """Детали точки.

    - Заблокированные будущие точки не отдаём (история 1.2).
    - Для пройденной точки отдаём панораму, справку и факт без задачи
      (фронтенд сам решает, что показывать, по полю ``status``).
    - ``story_text`` и ``fact_text`` отдаются всегда, но фронтенд
      показывает их только после верного ответа (истории 2.1, 2.2).
    """
    if not 1 <= order <= 10:
        raise HTTPException(status_code=404, detail="Точка не найдена")
    point = (
        await db.execute(select(Point).where(Point.order == order))
    ).scalar_one_or_none()
    if point is None:
        raise HTTPException(status_code=404, detail="Точка не найдена")

    progress = await _progress_map(db, user.id)
    pr = progress.get(point.id)
    if pr is None:
        raise HTTPException(status_code=500, detail="Прогресс точки не инициализирован")

    # Заблокированные будущие точки не раскрываем
    if pr.status == "locked" and order > user.current_point:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Сначала пройди предыдущие остановки",
        )

    # Для текущей точки, если она ещё locked, помечаем available
    if pr.status == "locked" and order == user.current_point:
        pr.status = "available"
        await db.commit()

    can_show_solution = (
        pr.status == "available"
        and pr.attempts_count >= 3
        and pr.auto_tutor_triggered
        and not pr.manual_solved
    )

    return PointDetailOut(
        order=point.order,
        title=point.title,
        story_text=point.story_text,
        fact_text=point.fact_text,
        text_description=point.text_description,
        lat=point.lat,
        lon=point.lon,
        initial_heading=point.initial_heading,
        initial_pitch=point.initial_pitch,
        task_text=point.task_text,
        task_type=point.task_type,  # type: ignore[arg-type]
        answer_options=point.answer_options,
        status=pr.status,  # type: ignore[arg-type]
        attempts_count=pr.attempts_count,
        hints_used=pr.hints_used,
        auto_tutor_triggered=pr.auto_tutor_triggered,
        can_show_solution=can_show_solution,
    )