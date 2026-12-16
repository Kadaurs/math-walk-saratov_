"""Роутер учителя: приглашения, ученики, управление (Эпик 6)."""
from __future__ import annotations

import logging
import secrets
import string
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Invitation, Point, Progress, Teacher, User
from app.schemas import (
    AddStudentIn,
    CloseInvitationIn,
    DeleteInvitationIn,
    FreeNumbersOut,
    InvitationBrief,
    InvitationCreateIn,
    InvitationCreateOut,
    InvitationDetailOut,
    InvitationListOut,
    PointStatusOut,
    ReleaseNumberIn,
    ReleaseNumberOut,
    StudentRowOut,
    TeacherRestoreIn,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/teacher", tags=["teacher"])

_ALPHABET = string.ascii_uppercase + string.digits
MAX_JOURNAL_NUMBER = 30


def _generate_code(length: int) -> str:
    """Генерирует код из букв латиницы и цифр."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


async def _get_invitation_by_token(
    db: AsyncSession, token: str
) -> Invitation:
    """Ищет приглашение по токену."""
    inv = (
        await db.execute(select(Invitation).where(Invitation.token == token))
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=404, detail="Приглашение не найдено")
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


@router.post("/create", response_model=InvitationCreateOut)
async def create_invitation(
    payload: InvitationCreateIn,
    db: AsyncSession = Depends(get_db),
) -> InvitationCreateOut:
    """Создаёт приглашение (история 6.7).

    Если передан ``teacher_code`` — используем существующего учителя.
    Если не передан — создаём нового учителя и генерируем код.
    """
    name = payload.name.strip()
    if not name:
        raise HTTPException(
            status_code=422, detail="Название класса не может быть пустым"
        )

    if payload.teacher_code:
        teacher_code = payload.teacher_code.strip().upper()
        teacher = (
            await db.execute(
                select(Teacher).where(Teacher.teacher_code == teacher_code)
            )
        ).scalar_one_or_none()
        if teacher is None:
            raise HTTPException(
                status_code=404,
                detail="Код учителя не найден. Проверьте код или создайте новое приглашение без кода",
            )
    else:
        teacher_code = _generate_code(10)
        while (
            await db.execute(
                select(Teacher).where(Teacher.teacher_code == teacher_code)
            )
        ).scalar_one_or_none() is not None:
            teacher_code = _generate_code(10)
        teacher = Teacher(teacher_code=teacher_code, name=name)
        db.add(teacher)
        await db.commit()
        await db.refresh(teacher)

    token = _generate_code(12)
    while (
        await db.execute(select(Invitation).where(Invitation.token == token))
    ).scalar_one_or_none() is not None:
        token = _generate_code(12)

    code = _generate_code(6)
    while (
        await db.execute(select(Invitation).where(Invitation.code == code))
    ).scalar_one_or_none() is not None:
        code = _generate_code(6)

    inv = Invitation(teacher_id=teacher.id, token=token, code=code, name=name)
    db.add(inv)
    await db.commit()
    await db.refresh(inv)

    logger.info(
        "Создано приглашение %s (код %s) для учителя %s",
        inv.token,
        inv.code,
        teacher.teacher_code,
    )
    return InvitationCreateOut(
        teacher_code=teacher.teacher_code,
        token=inv.token,
        code=inv.code,
        link=f"/join/{inv.token}",
    )


@router.post("/restore", response_model=InvitationListOut)
async def restore_teacher_post(
    payload: TeacherRestoreIn,
    db: AsyncSession = Depends(get_db),
) -> InvitationListOut:
    """Возврат учителя к приглашениям по коду через тело запроса (история 6.8)."""
    teacher_code = payload.teacher_code.strip().upper()
    return await _restore_teacher(db, teacher_code)


@router.get("/restore/{teacher_code}", response_model=InvitationListOut)
async def restore_teacher_get(
    teacher_code: str,
    db: AsyncSession = Depends(get_db),
) -> InvitationListOut:
    """Возврат учителя к приглашениям по коду (совместимость)."""
    return await _restore_teacher(db, teacher_code.strip().upper())


async def _restore_teacher(
    db: AsyncSession, teacher_code: str
) -> InvitationListOut:
    """Общая логика возврата учителя."""
    teacher = (
        await db.execute(
            select(Teacher).where(Teacher.teacher_code == teacher_code)
        )
    ).scalar_one_or_none()
    if teacher is None:
        raise HTTPException(status_code=404, detail="Код учителя не найден")

    invs = (
        await db.execute(
            select(Invitation)
            .where(Invitation.teacher_id == teacher.id)
            .order_by(Invitation.created_at.desc())
        )
    ).scalars().all()

    return InvitationListOut(
        teacher_code=teacher.teacher_code,
        teacher_name=teacher.name,
        invitations=[
            InvitationBrief(
                id=i.id,
                token=i.token,
                code=i.code,
                name=i.name,
                is_active=i.is_active,
                created_at=i.created_at,
            )
            for i in invs
        ],
    )


@router.get("/invitation/{token}", response_model=InvitationDetailOut)
async def get_invitation_detail(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> InvitationDetailOut:
    """Список учеников по приглашению (история 6.9)."""
    inv = await _get_invitation_by_token(db, token)

    points = (await db.execute(select(Point).order_by(Point.order))).scalars().all()
    users = (
        await db.execute(
            select(User)
            .where(User.invitation_id == inv.id)
            .order_by(User.journal_number.nullslast(), User.id)
        )
    ).scalars().all()

    students: list[StudentRowOut] = []
    for u in users:
        progress = (
            await db.execute(select(Progress).where(Progress.user_id == u.id))
        ).scalars().all()
        point_statuses: dict[int, PointStatusOut] = {}
        for p in progress:
            pt = next((pt for pt in points if pt.id == p.point_id), None)
            if pt:
                point_statuses[pt.order] = PointStatusOut(
                    status=p.status,
                    attempts=p.attempts_count,
                    hints_used=p.hints_used,
                )
        journal_released = (
            u.journal_number is None and u.journal_released_at is not None
        )
        students.append(
            StudentRowOut(
                user_id=u.id,
                journal_number=u.journal_number,
                session_code=u.session_code,
                current_point=u.current_point,
                is_completed=u.is_completed,
                journal_released=journal_released,
                point_statuses=point_statuses,
            )
        )

    return InvitationDetailOut(
        token=inv.token,
        name=inv.name,
        is_active=inv.is_active,
        students=students,
    )


@router.get(
    "/invitation/{token}/free-numbers", response_model=FreeNumbersOut
)
async def get_free_numbers(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> FreeNumbersOut:
    """Свободные номера для UI учителя (истории 6.10, 6.11)."""
    inv = await _get_invitation_by_token(db, token)
    numbers = await _free_numbers(db, inv.id)
    return FreeNumbersOut(free_numbers=numbers, total=len(numbers))


@router.post(
    "/invitation/{token}/release/{user_id}", response_model=ReleaseNumberOut
)
async def release_number(
    token: str,
    user_id: int,
    payload: ReleaseNumberIn,
    db: AsyncSession = Depends(get_db),
) -> ReleaseNumberOut:
    """Освобождение номера ученика (история 6.10).

    Проверяет, что ученик принадлежит этому приглашению.
    Ставит ``journal_released_at`` и ``journal_released_by``,
    обнуляет ``journal_number``. Прогресс сохраняется.
    """
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Освобождение не подтверждено")

    inv = await _get_invitation_by_token(db, token)

    user = (
        await db.execute(select(User).where(User.id == user_id))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Ученик не найден")
    if user.invitation_id != inv.id:
        raise HTTPException(
            status_code=403,
            detail="Ученик не принадлежит этому приглашению",
        )

    teacher = await db.get(Teacher, inv.teacher_id)
    user.journal_released_at = datetime.now(timezone.utc)
    user.journal_released_by = teacher.id if teacher else None
    user.journal_number = None
    await db.commit()

    message = "Номер освобождён"
    if user.is_completed:
        message = "Номер освобождён (ученик уже завершил экскурсию)"
    logger.info(
        "Учитель %s освободил номер ученика %s", inv.teacher_id, user.session_code
    )
    return ReleaseNumberOut(ok=True, message=message)


@router.post("/invitation/{token}/add", response_model=StudentRowOut)
async def add_student(
    token: str,
    payload: AddStudentIn,
    db: AsyncSession = Depends(get_db),
) -> StudentRowOut:
    """Добавление ученика по коду сессии (история 6.11).

    Проверки:
    - приглашение существует;
    - код сессии существует;
    - номер в диапазоне 1–30;
    - номер свободен в этом приглашении;
    - ученик не в другом приглашении (перепривязку делает учитель
      через отдельный эндпоинт — для MVP возвращаем 409).
    """
    inv = await _get_invitation_by_token(db, token)

    if not (1 <= payload.journal_number <= MAX_JOURNAL_NUMBER):
        raise HTTPException(
            status_code=422,
            detail=f"Номер должен быть от 1 до {MAX_JOURNAL_NUMBER}",
        )

    user = (
        await db.execute(
            select(User).where(User.session_code == payload.session_code.upper())
        )
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Код сессии не найден")

    if user.invitation_id is not None and user.invitation_id != inv.id:
        raise HTTPException(
            status_code=409,
            detail=(
                "Ученик уже в группе другого учителя. "
                "Попросите ученика выйти из старой группы или удалите старое приглашение"
            ),
        )

    existing = (
        await db.execute(
            select(User).where(
                User.invitation_id == inv.id,
                User.journal_number == payload.journal_number,
                User.id != user.id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=409, detail="Этот номер уже занят в этом приглашении"
        )

    user.invitation_id = inv.id
    user.journal_number = payload.journal_number
    user.added_by_teacher_at = datetime.now(timezone.utc)
    user.journal_released_at = None
    user.journal_released_by = None
    await db.commit()

    logger.info(
        "Учитель %s добавил ученика %s под номером %s",
        inv.teacher_id,
        user.session_code,
        user.journal_number,
    )
    return StudentRowOut(
        user_id=user.id,
        journal_number=user.journal_number,
        session_code=user.session_code,
        current_point=user.current_point,
        is_completed=user.is_completed,
        journal_released=False,
        point_statuses={},
    )


@router.post("/invitation/{token}/close")
async def close_invitation(
    token: str,
    payload: CloseInvitationIn,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Закрытие приглашения (история 6.12)."""
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Закрытие не подтверждено")

    inv = await _get_invitation_by_token(db, token)
    inv.is_active = False
    inv.closed_at = datetime.now(timezone.utc)
    await db.commit()
    logger.info("Приглашение %s закрыто", inv.token)
    return {"ok": True, "message": "Приглашение закрыто"}


@router.post("/invitation/{token}/delete")
async def delete_invitation(
    token: str,
    payload: DeleteInvitationIn,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Удаление приглашения (история 6.13).

    Отвязывает учеников: ``invitation_id = None``, ``journal_number = None``,
    ``journal_released_at = None``, ``journal_released_by = None``,
    ``added_by_teacher_at = None``. Прогресс сохраняется.
    """
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Удаление не подтверждено")

    inv = await _get_invitation_by_token(db, token)

    users = (
        await db.execute(select(User).where(User.invitation_id == inv.id))
    ).scalars().all()
    for u in users:
        u.invitation_id = None
        u.journal_number = None
        u.journal_released_at = None
        u.journal_released_by = None
        u.added_by_teacher_at = None

    await db.delete(inv)
    await db.commit()
    logger.info("Приглашение %s удалено", inv.token)
    return {"ok": True, "message": "Приглашение удалено"}