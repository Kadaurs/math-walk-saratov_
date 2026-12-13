"""Чат с ИИ-наставником."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import ChatMessage, Point, User
from app.schemas import ChatIn, ChatMessageOut, ChatOut
from app.services.ai_tutor import AITutorService

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/history/{order}", response_model=list[ChatMessageOut])
async def get_history(
    order: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ChatMessageOut]:
    """Последние 10 сообщений диалога по точке."""
    point = (
        await db.execute(select(Point).where(Point.order == order))
    ).scalar_one_or_none()
    if point is None:
        raise HTTPException(status_code=404, detail="Точка не найдена")
    rows = (
        await db.execute(
            select(ChatMessage)
            .where(
                ChatMessage.user_id == user.id, ChatMessage.point_id == point.id
            )
            .order_by(ChatMessage.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return [ChatMessageOut.model_validate(r) for r in reversed(rows)]


@router.post("/chat", response_model=ChatOut)
async def chat(
    payload: ChatIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatOut:
    """Отправка сообщения наставнику с учётом лимитов и фильтров."""
    point = (
        await db.execute(select(Point).where(Point.order == payload.point_order))
    ).scalar_one_or_none()
    if point is None:
        raise HTTPException(status_code=404, detail="Точка не найдена")

    tutor = AITutorService(db)
    result = await tutor.handle_message(user, point, payload.message)

    # Отдаём последние 10 сообщений истории для UI
    rows = (
        await db.execute(
            select(ChatMessage)
            .where(
                ChatMessage.user_id == user.id, ChatMessage.point_id == point.id
            )
            .order_by(ChatMessage.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    history = [ChatMessageOut.model_validate(r) for r in reversed(rows)]

    return ChatOut(
        reply=result.reply,
        messages_left=result.messages_left,
        auto=result.auto,
        history=history,
    )