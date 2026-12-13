"""Проверка ответов и пошаговое решение."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Point, Progress, User
from app.schemas import AnswerIn, AnswerOut, SolutionOut
from app.services.ai_tutor import AITutorService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/points", tags=["tasks"])

ATTEMPTS_LIMIT = 3


async def _get_point_and_progress(
    db: AsyncSession, user: User, order: int
) -> tuple[Point, Progress]:
    """Возвращает точку и прогресс, проверяет доступ."""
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
        raise HTTPException(status_code=500, detail="Прогресс точки не найден")
    if pr.status == "locked" and order > user.current_point:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Сначала пройди предыдущие остановки",
        )
    return point, pr


def _normalize_answer(answer: int | str) -> tuple[str, str | None]:
    """Очищает ответ и возвращает (значение, сообщение-ошибку)."""
    if isinstance(answer, str):
        cleaned = answer.strip()
        # Убираем незначащие символы вокруг
        cleaned = cleaned.strip(" .,;:!?")
        if not cleaned:
            return "", "Поле ответа пустое. Введите число или выберите вариант."
        return cleaned, None
    return str(answer), None


@router.post("/{order}/answer", response_model=AnswerOut)
async def submit_answer(
    order: int,
    payload: AnswerIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AnswerOut:
    """Проверяет ответ ученика."""
    point, pr = await _get_point_and_progress(db, user, order)

    if pr.status in ("solved", "solved_with_help"):
        return AnswerOut(
            correct=True,
            attempts_left=0,
            auto_tutor_triggered=pr.auto_tutor_triggered,
            can_show_solution=False,
            message="Эта точка уже пройдена.",
            status=pr.status,  # type: ignore[arg-type]
        )

    normalized, err = _normalize_answer(payload.answer)
    if err is not None:
        raise HTTPException(status_code=422, detail=err)

    # Отрицательное число
    if point.task_type == "numeric":
        try:
            value: int | str = int(normalized)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail="Похоже, в поле лишние символы. Введите, пожалуйста, просто число.",
            )
        if value < 0:
            raise HTTPException(
                status_code=422,
                detail="Подумай, может ли ответ быть отрицательным?",
            )
        correct = value == int(point.correct_answer)
    else:
        # choice — сравниваем без учёта регистра
        correct = normalized.lower() == str(point.correct_answer).strip().lower()

    if correct:
        pr.status = "solved"
        pr.manual_solved = True
        pr.updated_at = pr.updated_at  # триггер onupdate
        user.is_completed = order == 10 and _all_previous_solved(db, user)  # type: ignore[arg-type]
        # Разблокируем следующую точку
        await _unlock_next(db, user, order)
        await db.commit()
        return AnswerOut(
            correct=True,
            attempts_left=max(0, ATTEMPTS_LIMIT - pr.attempts_count),
            auto_tutor_triggered=pr.auto_tutor_triggered,
            can_show_solution=False,
            message="Молодец! Ответ верный.",
            status="solved",
        )

    pr.attempts_count += 1
    auto_triggered = False
    if pr.attempts_count >= ATTEMPTS_LIMIT and not pr.auto_tutor_triggered:
        pr.auto_tutor_triggered = True
        auto_triggered = True
    await db.commit()

    if auto_triggered:
        # Авторазбор не расходует лимит
        tutor = AITutorService(db)
        try:
            await tutor.auto_explain(user, point, pr.attempts_count)
        except Exception:  # noqa: BLE001
            logger.exception("Не удалось выполнить авторазбор")

    attempts_left = max(0, ATTEMPTS_LIMIT - pr.attempts_count)
    can_show_solution = pr.attempts_count >= ATTEMPTS_LIMIT and pr.auto_tutor_triggered
    return AnswerOut(
        correct=False,
        attempts_left=attempts_left,
        auto_tutor_triggered=pr.auto_tutor_triggered,
        can_show_solution=can_show_solution,
        message="Ответ неверный. Попробуйте ещё раз или попросите подсказку",
        status="available",
    )


async def _all_previous_solved(db: AsyncSession, user: User) -> bool:
    """Проверяет, что предыдущие точки решены."""
    from app.models import Point as P

    points = (await db.execute(select(P).order_by(P.order))).scalars().all()
    progress = (
        await db.execute(select(Progress).where(Progress.user_id == user.id))
    ).scalars().all()
    by_point = {p.point_id: p for p in progress}
    for pt in points:
        pr = by_point.get(pt.id)
        if pr is None or pr.status not in ("solved", "solved_with_help"):
            return False
    return True


async def _unlock_next(db: AsyncSession, user: User, order: int) -> None:
    """Разблокирует следующую точку, если текущая решена."""
    if order >= 10:
        user.is_completed = True
        return
    user.current_point = max(user.current_point, order + 1)
    next_point = (
        await db.execute(select(Point).where(Point.order == user.current_point))
    ).scalar_one_or_none()
    if next_point is not None:
        next_pr = (
            await db.execute(
                select(Progress).where(
                    Progress.user_id == user.id, Progress.point_id == next_point.id
                )
            )
        ).scalar_one_or_none()
        if next_pr is not None and next_pr.status == "locked":
            next_pr.status = "available"


@router.post("/{order}/solution", response_model=SolutionOut)
async def show_solution(
    order: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SolutionOut:
    """Отдаёт пошаговое решение (только после 3 ошибок + авторазбора)."""
    point, pr = await _get_point_and_progress(db, user, order)
    if pr.status == "solved":
        raise HTTPException(
            status_code=409,
            detail="Ты уже решил эту задачу самостоятельно — решение не нужно.",
        )
    if pr.attempts_count < ATTEMPTS_LIMIT or not pr.auto_tutor_triggered:
        raise HTTPException(
            status_code=409,
            detail="Решение станет доступно после 3 неверных попыток.",
        )
    pr.status = "solved_with_help"
    pr.hints_used = True
    await db.commit()
    await _unlock_next(db, user, order)
    await db.commit()

    steps = list(point.hints) if point.hints else ["Шаги решения недоступны."]
    return SolutionOut(
        steps=steps,
        correct_answer=point.correct_answer,
        status="solved_with_help",
    )