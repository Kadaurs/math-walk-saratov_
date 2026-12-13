"""Сервис ИИ-наставника: фильтры, лимиты, провайдер, логирование."""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import AIRequestLog, ChatMessage, Point, Progress, User

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Ты — добрый помощник для второклассника на математической прогулке по Саратову. "
    "Ты НИКОГДА не называешь числовой ответ задачи. "
    "На просьбу сказать ответ отвечай: "
    "«Я не могу назвать ответ, но давай решим вместе. С чего начнём?» "
    "Ты задаёшь наводящие вопросы, хвалишь за старание, объясняешь простыми словами. "
    "Если ученик грубит или говорит не по теме, мягко возвращай его к задаче. "
    "Отвечай коротко: 1–3 предложения."
)

PROFANITY = {
    "дурак", "дура", "идиот", "идиотка", "тупой", "тупая", "блин",
    "чёрт", "черт", "капец", "фигня", "отстань", "надоел", "надоела",
}

REFUSAL_ANSWER = (
    "Я не могу назвать ответ, но давай решим вместе. С чего начнём?"
)
LIMIT_REACHED_TEXT = "Давай попробуем ещё раз с новыми силами"
OFFTOPIC_RETURN = (
    "Давай вернёмся к задаче — у нас ещё есть интересные шаги впереди. "
    "Что тебе подсказывает условие?"
)

# Регулярка на попытки попросить прямой ответ
_ANSWER_REQUEST_RE = re.compile(
    r"\b(скажи|назови|дай|подскажи)\b[^.?!]{0,20}\b(ответ|решение|число|цифр)",
    re.IGNORECASE,
)


@dataclass
class TutorReply:
    """Результат ответа наставника."""

    reply: str
    messages_left: int
    auto: bool


def _contains_profanity(text: str) -> bool:
    """Проверяет на нецензурную/грубую лексику (простой фильтр)."""
    lowered = text.lower()
    return any(word in lowered for word in PROFANITY)


def _is_answer_request(text: str) -> bool:
    """Просит ли ученик назвать числовой ответ."""
    return bool(_ANSWER_REQUEST_RE.search(text))


def _is_offtopic(text: str, task_text: str) -> bool:
    """Офтопик — если ни одного математического/предметного слова."""
    math_words = {
        "сколько", "слож", "выч", "плюс", "минус", "задач", "услов",
        "ответ", "реш", "чисел", "цифр", "перв", "втор", "трет",
        "больше", "меньше", "всего", "итог", "сумм", "разност",
        "умнож", "дел", "груп", "цвет", "машин", "цветов", "людей",
    }
    lowered = text.lower()
    if any(w in lowered for w in math_words):
        return False
    # Короткие приветствия/эмоции — не офтопик
    if len(lowered.split()) <= 2:
        return False
    return True


class AITutorService:
    """Наставник: провайдер (реальный или эмулятор) + фильтры + логирование."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.settings = get_settings()

    async def _count_manual(self, user_id: int, point_id: int) -> int:
        """Сколько ручных сообщений ученика по точке."""
        result = await self.db.execute(
            select(func.count(ChatMessage.id)).where(
                ChatMessage.user_id == user_id,
                ChatMessage.point_id == point_id,
                ChatMessage.role == "user",
                ChatMessage.is_auto.is_(False),
            )
        )
        return int(result.scalar_one())

    async def _history(self, user_id: int, point_id: int, limit: int = 10) -> list[ChatMessage]:
        """Последние сообщения диалога (в обратном порядке из БД — переворачиваем)."""
        result = await self.db.execute(
            select(ChatMessage)
            .where(ChatMessage.user_id == user_id, ChatMessage.point_id == point_id)
            .order_by(ChatMessage.created_at.desc())
            .limit(limit)
        )
        return list(reversed(result.scalars().all()))

    async def _call_provider(
        self, messages: list[dict[str, str]]
    ) -> tuple[str, dict[str, Any]]:
        """Вызов провайдера. Возвращает (reply, raw) или бросает исключение."""
        if not self.settings.ai_enabled:
            # Эмулятор: реагирует наводящими вопросами
            last_user = next(
                (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
            )
            return self._emulator_reply(last_user), {"emulator": True}

        url = f"{self.settings.ai_base_url.rstrip('/')}/chat/completions"
        payload = {
            "model": self.settings.ai_model,
            "messages": messages,
            "temperature": 0.4,
            "max_tokens": 300,
        }
        headers = {"Authorization": f"Bearer {self.settings.ai_api_key}"}
        async with httpx.AsyncClient(timeout=self.settings.ai_timeout_seconds) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        reply = data["choices"][0]["message"]["content"].strip()
        return reply, data

    def _emulator_reply(self, user_text: str) -> str:
        """Эмулятор наставника: только наводящие вопросы, без ответа."""
        lowered = user_text.lower()
        if _is_answer_request(user_text):
            return REFUSAL_ANSWER
        if "не понимаю" in lowered or "непонятно" in lowered or "услови" in lowered:
            return (
                "Давай разберём условие по шагам: что известно? "
                "Прочитай первое предложение и скажи, о чём оно."
            )
        if "как" in lowered or "считать" in lowered or "реши" in lowered:
            return (
                "Хороший вопрос! Подумай, это сложение или вычитание? "
                "Какие числа нам даны в условии?"
            )
        if "подсказ" in lowered or "помог" in lowered:
            return (
                "Подсказка: найди в задаче числа и подумай, что с ними нужно сделать. "
                "Это сложение, вычитание или умножение?"
            )
        return (
            "Интересно! А что именно в задаче непонятно — условие или как считать? "
            "Расскажи, и мы разберёмся вместе."
        )

    async def handle_message(
        self, user: User, point: Point, text: str
    ) -> TutorReply:
        """Обрабатывает ручное сообщение ученика (лимит 10)."""
        manual_count = await self._count_manual(user.id, point.id)
        if manual_count >= self.settings.ai_manual_message_limit:
            return TutorReply(
                reply=LIMIT_REACHED_TEXT,
                messages_left=0,
                auto=False,
            )

        # Фильтры безопасности до отправки в модель
        if _contains_profanity(text):
            safe_reply = (
                "Давай говорить по-доброму. Я рядом и помогу с задачей — "
                "с какого шага начнём?"
            )
            await self._persist_chat(user.id, point.id, "user", text, is_auto=False)
            await self._persist_chat(user.id, point.id, "assistant", safe_reply, is_auto=False)
            remaining = self.settings.ai_manual_message_limit - manual_count - 1
            return TutorReply(reply=safe_reply, messages_left=max(0, remaining), auto=False)

        if _is_answer_request(text):
            await self._persist_chat(user.id, point.id, "user", text, is_auto=False)
            await self._persist_chat(
                user.id, point.id, "assistant", REFUSAL_ANSWER, is_auto=False
            )
            remaining = self.settings.ai_manual_message_limit - manual_count - 1
            return TutorReply(
                reply=REFUSAL_ANSWER, messages_left=max(0, remaining), auto=False
            )

        if _is_offtopic(text, point.task_text):
            await self._persist_chat(user.id, point.id, "user", text, is_auto=False)
            await self._persist_chat(
                user.id, point.id, "assistant", OFFTOPIC_RETURN, is_auto=False
            )
            remaining = self.settings.ai_manual_message_limit - manual_count - 1
            return TutorReply(
                reply=OFFTOPIC_RETURN, messages_left=max(0, remaining), auto=False
            )

        # Собираем историю для контекста
        history = await self._history(user.id, point.id, limit=8)
        messages: list[dict[str, str]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "system",
                "content": (
                    f"Точка: {point.title}. Задача: {point.task_text}. "
                    "Правильный ответ НЕ называй. Веди ученика вопросами."
                ),
            },
        ]
        for m in history:
            messages.append({"role": m.role, "content": m.content})
        messages.append({"role": "user", "content": text})

        await self._persist_chat(user.id, point.id, "user", text, is_auto=False)

        started = time.perf_counter()
        error: str | None = None
        raw: dict[str, Any] = {}
        try:
            reply, raw = await self._call_provider(messages)
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
            logger.warning("Ошибка ИИ-наставника: %s", error)
            reply = (
                "Наставник не может ответить прямо сейчас. Попробуйте позже."
            )
        latency_ms = int((time.perf_counter() - started) * 1000)

        # Пост-фильтр: если модель всё же выдала число из ответа, заменим
        if _leaks_answer(reply, point):
            reply = REFUSAL_ANSWER

        await self._persist_chat(user.id, point.id, "assistant", reply, is_auto=False)
        await self._log_ai(
            user.id,
            point.id,
            {"messages": messages},
            {"reply": reply, "raw": raw},
            latency_ms,
            error,
        )

        remaining = self.settings.ai_manual_message_limit - manual_count - 1
        return TutorReply(reply=reply, messages_left=max(0, remaining), auto=False)

    async def auto_explain(
        self, user: User, point: Point, failed_attempts: int
    ) -> TutorReply:
        """Автоматический разбор после 3 ошибок — не расходует лимит."""
        prompt = (
            f"Ученик ошибся {failed_attempts} раз в задаче: {point.task_text}. "
            "Дай короткий разбор хода решения (3–5 шагов) БЕЗ числового ответа. "
            "Обращайся по-доброму, подбадривай."
        )
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "system",
                "content": (
                    f"Точка: {point.title}. Задача: {point.task_text}. "
                    "Ответ НЕ называй."
                ),
            },
            {"role": "user", "content": prompt},
        ]

        started = time.perf_counter()
        error: str | None = None
        raw: dict[str, Any] = {}
        try:
            reply, raw = await self._call_provider(messages)
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
            logger.warning("Ошибка авторазбора ИИ: %s", error)
            reply = (
                "Давай разберём задачу по шагам. Сначала прочитай условие и найди "
                "все числа. Подумай, что с ними нужно сделать: сложить, вычесть "
                "или умножить? Затем выполни действие по порядку."
            )
        latency_ms = int((time.perf_counter() - started) * 1000)

        if _leaks_answer(reply, point):
            reply = (
                "Давай разберём задачу по шагам, без готового ответа. "
                "Сначала выпиши числа из условия, потом реши, какое действие подходит."
            )

        await self._persist_chat(user.id, point.id, "assistant", reply, is_auto=True)
        await self._log_ai(
            user.id,
            point.id,
            {"messages": messages, "auto": True},
            {"reply": reply, "raw": raw},
            latency_ms,
            error,
        )
        # Авто-сообщения не считаются в лимите
        manual_count = await self._count_manual(user.id, point.id)
        remaining = self.settings.ai_manual_message_limit - manual_count
        return TutorReply(reply=reply, messages_left=max(0, remaining), auto=True)

    async def _persist_chat(
        self, user_id: int, point_id: int, role: str, content: str, is_auto: bool
    ) -> None:
        """Сохраняет сообщение в ChatMessage."""
        self.db.add(
            ChatMessage(
                user_id=user_id,
                point_id=point_id,
                role=role,
                content=content,
                is_auto=is_auto,
            )
        )
        await self.db.commit()

    async def _log_ai(
        self,
        user_id: int,
        point_id: int,
        request_payload: dict[str, Any],
        response_payload: dict[str, Any],
        latency_ms: int,
        error: str | None,
    ) -> None:
        """Пишет AIRequestLog."""
        self.db.add(
            AIRequestLog(
                user_id=user_id,
                point_id=point_id,
                request_payload=request_payload,
                response_payload=response_payload,
                latency_ms=latency_ms,
                error=error,
            )
        )
        await self.db.commit()


def _leaks_answer(reply: str, point: Point) -> bool:
    """Грубая проверка: не назван ли в ответе правильный числовой ответ."""
    if point.task_type != "numeric":
        return False
    try:
        correct = int(point.correct_answer)
    except (TypeError, ValueError):
        return False
    return bool(re.search(rf"\b{correct}\b", reply))