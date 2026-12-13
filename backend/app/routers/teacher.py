"""Роутер учителя: приглашения, ученики, управление (Эпик 6)."""
from __future__ import annotations

import secrets
import string
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Invitation, Point, Progress, Teacher, User
from app.schemas import (
    InvitationCreateIn,
    InvitationCreateOut,
    InvitationListOut,
    InvitationDetailOut,
    StudentRowOut,
    AddStudentIn,
    ReleaseNumberOut,
)

router = APIRouter(prefix="/api/teacher", tags=["teacher"])

_ALPHABET = string.ascii_uppercase + string.digits


def _generate_code(length: int) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


@router.post("/create", response_model=InvitationCreateOut)
async def create_invitation(
    payload: InvitationCreateIn,
    db: AsyncSession = Depends(get_db),
) -> InvitationCreateOut:
    """Создаёт приглашение (история 6.7)."""
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Название класса не может быть пустым")

    # Ищем учителя по коду или создаём нового
    teacher_code = payload.teacher_code or _generate_code(10)
    teacher = (
        await db.execute(select(Teacher).where(Teacher.teacher_code == teacher_code))
    ).scalar_one_or_none()
    if teacher is None:
        teacher = Teacher(teacher_code=teacher_code, name=name)
        db.add(teacher)
        await db.commit()
        await db.refresh(teacher)

    token = _generate_code(12)
    code = _generate_code(6)
    inv = Invitation(teacher_id=teacher.id, token=token, code=code, name=name)
    db.add(inv)
    await db.commit()
    await db.refresh(inv)

    return InvitationCreateOut(
        teacher_code=teacher.teacher_code,
        token=inv.token,
        code=inv.code,
        link=f"/join/{inv.token}",
    )


@router.get("/restore/{teacher_code}", response_model=InvitationListOut)
async def restore_teacher(
    teacher_code: str,
    db: AsyncSession = Depends(get_db),
) -> InvitationListOut:
    """Возврат учителя к приглашениям по коду (история 6.8)."""
    teacher = (
        await db.execute(select(Teacher).where(Teacher.teacher_code == teacher_code.upper()))
    ).scalar_one_or_none()
    if teacher is None:
        raise HTTPException(status_code=404, detail="Код учителя не найден")
    invs = (
        await db.execute(
            select(Invitation).where(Invitation.teacher_id == teacher.id).order_by(Invitation.created_at.desc())
        )
    ).scalars().all()
    return InvitationListOut(
        teacher_code=teacher.teacher_code,
        teacher_name=teacher.name,
        invitations=[
            {
                "id": i.id,
                "token": i.token,
                "code": i.code,
                "name": i.name,
                "is_active": i.is_active,
                "created_at": i.created_at,
            }
            for i in invs
        ],
    )


@router.get("/invitation/{token}", response_model=InvitationDetailOut)
async def get_invitation_detail(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> InvitationDetailOut:
    """Список учеников по приглашению (история 6.9)."""
    inv = (
        await db.execute(select(Invitation).where(Invitation.token == token))
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=404, detail="Приглашение не найдено")

    points = (await db.execute(select(Point).order_by(Point.order))).scalars().all()
    users = (
        await db.execute(
            select(User).where(User.invitation_id == inv.id).order_by(User.journal_number)
        )
    ).scalars().all()

    students = []
    for u in users:
        progress = (
            await db.execute(select(Progress).where(Progress.user_id == u.id))
        ).scalars().all()
        point_statuses = {}
        for p in progress:
            pt = next((pt for pt in points if pt.id == p.point_id), None)
            if pt:
                point_statuses[pt.order] = {
                    "status": p.status,
                    "attempts": p.attempts_count,
                    "hints_used": p.hints_used,
                }
        students.append(
            StudentRowOut(
                journal_number=u.journal_number,
                session_code=u.session_code,
                current_point=u.current_point,
                is_completed=u.is_completed,
                point_statuses=point_statuses,
            )
        )

    return InvitationDetailOut(
        token=inv.token,
        name=inv.name,
        is_active=inv.is_active,
        students=students,
    )


@router.post("/invitation/{token}/release/{user_id}", response_model=ReleaseNumberOut)
async def release_number(
    token: str,
    user_id: int,
    db: AsyncSession = Depends(get_db),
) -> ReleaseNumberOut:
    """Освобождение номера ученика (история 6.10)."""
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Ученик не найден")
    user.journal_number = None
    await db.commit()
    return ReleaseNumberOut(ok=True, message="Номер освобождён")


@router.post("/invitation/{token}/add", response_model=StudentRowOut)
async def add_student(
    token: str,
    payload: AddStudentIn,
    db: AsyncSession = Depends(get_db),
) -> StudentRowOut:
    """Добавление ученика по коду сессии (история 6.11)."""
    inv = (
        await db.execute(select(Invitation).where(Invitation.token == token))
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=404, detail="Приглашение не найдено")

    user = (
        await db.execute(select(User).where(User.session_code == payload.session_code.upper()))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Код сессии не найден")

    if user.invitation_id is not None and user.invitation_id != inv.id:
        raise HTTPException(status_code=409, detail="Ученик уже в группе другого учителя")

    # Проверяем, что номер свободен
    existing = (
        await db.execute(
            select(User).where(
                User.invitation_id == inv.id, User.journal_number == payload.journal_number
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Этот номер уже занят")

    user.invitation_id = inv.id
    user.journal_number = payload.journal_number
    await db.commit()

    return StudentRowOut(
        journal_number=user.journal_number,
        session_code=user.session_code,
        current_point=user.current_point,
        is_completed=user.is_completed,
        point_statuses={},
    )


@router.post("/invitation/{token}/close")
async def close_invitation(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Закрытие приглашения (история 6.12)."""
    inv = (
        await db.execute(select(Invitation).where(Invitation.token == token))
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=404, detail="Приглашение не найдено")
    inv.is_active = False
    inv.closed_at = datetime.now(timezone.utc)
    await db.commit()
    return {"ok": True, "message": "Приглашение закрыто"}


@router.post("/invitation/{token}/delete")
async def delete_invitation(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Удаление приглашения (история 6.13)."""
    inv = (
        await db.execute(select(Invitation).where(Invitation.token == token))
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=404, detail="Приглашение не найдено")
    # Отвязываем учеников
    users = (
        await db.execute(select(User).where(User.invitation_id == inv.id))
    ).scalars().all()
    for u in users:
        u.invitation_id = None
        u.journal_number = None
    await db.delete(inv)
    await db.commit()
    return {"ok": True, "message": "Приглашение удалено"}