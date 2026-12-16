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
from app.models import AIRequestLog, ChatMessage, Point, User

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Ты — добрый помощник для ученика 2–4 класса на математической прогулке по Саратову. "
    "Ты НИКОГДА не называешь числовой ответ задачи и НИКОГДА не подсказываешь, "
    "какое именно действие (сложение, вычитание, умножение, деление) нужно выполнить. "
    "Ты только задаёшь наводящие вопросы и помогаешь ученику самому догадаться. "
    "На просьбу сказать ответ отвечай: "
    "«Я не могу назвать ответ, но давай решим вместе. С чего начнём?» "
    "Задачи бывают разные: в одно действие, в два-три действия, на время, "
    "на разные единицы измерения (метры, сантиметры, рубли, часы), с лишними данными. "
    "Помогай ребёнку отличать важное от лишнего, но не называй действие. "
    "Если ученик грубит или говорит не по теме, мягко возвращай его к задаче. "
    "Отвечай коротко: 1–2 предложения, не больше. "
    "Не пиши в ответе слова «Пользователь» и «Ассистент»."
    "Никогда не используй слова «вычтем», «сложим», «умножим», «разделим», «прибавим», «отнимем». Вместо этого спрашивай: «Что нам известно?», «В каких единицах измерения?», «Как сравнить эти числа?»."
    "Если ученик ответил верно — похвали его и предложи перейти к следующему шагу, не повторяй вопрос."
    "Похвали ученика, если он дал финальный правильный ответ"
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
        # Арифметика
        "сколько", "слож", "выч", "плюс", "минус", "задач", "услов",
        "ответ", "реш", "чисел", "цифр", "перв", "втор", "трет",
        "больше", "меньше", "всего", "итог", "сумм", "разност",
        "умнож", "дел", "груп", "цвет",
        # Время
        "час", "минут", "секунд", "утр", "вечер", "день", "сутк",
        # Единицы измерения
        "метр", "сантиметр", "километр", "миллиметр",
        "грамм", "килограмм", "литр",
        # Деньги
        "рубл", "стоил", "цена", "стоимость", "копе",
        # Предметные слова из задач
        "машин", "цветов", "людей", "шаров", "колонн", "спектакл",
        "тюльпан", "клумб", "фонар", "арк", "фотограф",
    }
    lowered = text.lower()
    if any(w in lowered for w in math_words):
        return False
    # Короткие приветствия/эмоции — не офтопик
    if len(lowered.split()) <= 2:
        return False
    return True


def _leaks_answer(reply: str, point: Point) -> bool:
    """Проверяет, не назван ли в ответе правильный числовой ответ."""
    if point.task_type != "numeric":
        return False
    try:
        correct = int(point.correct_answer)
    except (TypeError, ValueError):
        return False
    return bool(re.search(rf"\b{correct}\b", reply))

_ACTION_WORDS = (
    "вычтем", "вычесть", "вычитаем", "вычитание",
    "сложим", "сложить", "складываем", "сложение",
    "умножим", "умножить", "умножаем", "умножение",
    "разделим", "разделить", "делим", "деление",
    "прибавим", "прибавить", "прибавляем",
    "отнимем", "отнять", "отнимаем",
)

ACTION_REFUSAL = (
    "Давай подумаем вместе: что нам известно в задаче? "
    "Прочитай условие и скажи, какие числа ты видишь."
)


def _names_action(reply: str) -> bool:
    """Проверяет, называет ли ответ математическое действие."""
    lowered = reply.lower()
    return any(w in lowered for w in _ACTION_WORDS)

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

    async def _history(
        self, user_id: int, point_id: int, limit: int = 10
    ) -> list[ChatMessage]:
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
            "max_tokens": 150,
        }
        headers = {"Authorization": f"Bearer {self.settings.ai_api_key}"}
        async with httpx.AsyncClient(
            timeout=self.settings.ai_timeout_seconds
        ) as client:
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
        if (
            "не понимаю" in lowered
            or "непонятно" in lowered
            or "услови" in lowered
        ):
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
            await self._persist_chat(
                user.id, point.id, "user", text,
                is_auto=False, contains_answer=False, blocked=False,
            )
            await self._persist_chat(
                user.id, point.id, "assistant", safe_reply,
                is_auto=False, contains_answer=False, blocked=False,
            )
            remaining = self.settings.ai_manual_message_limit - manual_count - 1
            return TutorReply(
                reply=safe_reply, messages_left=max(0, remaining), auto=False
            )

        if _is_answer_request(text):
            await self._persist_chat(
                user.id, point.id, "user", text,
                is_auto=False, contains_answer=False, blocked=False,
            )
            await self._persist_chat(
                user.id, point.id, "assistant", REFUSAL_ANSWER,
                is_auto=False, contains_answer=False, blocked=False,
            )
            remaining = self.settings.ai_manual_message_limit - manual_count - 1
            return TutorReply(
                reply=REFUSAL_ANSWER, messages_left=max(0, remaining), auto=False
            )

        if _is_offtopic(text, point.task_text):
            await self._persist_chat(
                user.id, point.id, "user", text,
                is_auto=False, contains_answer=False, blocked=False,
            )
            await self._persist_chat(
                user.id, point.id, "assistant", OFFTOPIC_RETURN,
                is_auto=False, contains_answer=False, blocked=False,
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
                    "Правильный ответ НЕ называй. Веди ученика вопросами. "
                    "Если в задаче есть лишние данные — помоги их отличить."
                ),
            },
        ]
        for m in history:
            if m.role == "assistant" and _names_action(m.content):
                continue
            messages.append({"role": m.role, "content": m.content})

        await self._persist_chat(
            user.id, point.id, "user", text,
            is_auto=False, contains_answer=False, blocked=False,
        )

        started = time.perf_counter()
        error: str | None = None
        raw: dict[str, Any] = {}
        contains_answer = False
        blocked = False
        try:
            reply, raw = await self._call_provider(messages)
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
            logger.warning("Ошибка ИИ-наставника: %s", error)
            reply = "Наставник не может ответить прямо сейчас. Попробуйте позже."
        latency_ms = int((time.perf_counter() - started) * 1000)

        # Пост-фильтр: если модель всё же выдала число из ответа, заменим
        if _leaks_answer(reply, point):
            contains_answer = True
            blocked = True
            reply = REFUSAL_ANSWER
        if history:
            last_assistant = next(
                (m.content for m in reversed(history) if m.role == "assistant"), ""
            )
            if last_assistant and reply.strip().lower() == last_assistant.strip().lower():
                reply = "Отлично! Ты справился с этим шагом. Что будем делать дальше?"
        if _names_action(reply):
            blocked = True
            reply = ACTION_REFUSAL

        await self._persist_chat(
            user.id, point.id, "assistant", reply,
            is_auto=False, contains_answer=contains_answer, blocked=blocked,
        )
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
        contains_answer = False
        blocked = False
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
            contains_answer = True
            blocked = True
            reply = (
                "Давай разберём задачу по шагам, без готового ответа. "
                "Сначала выпиши числа из условия, потом реши, какое действие подходит."
            )

        if _names_action(reply):
            blocked = True
            reply = ACTION_REFUSAL

        await self._persist_chat(
            user.id, point.id, "assistant", reply,
            is_auto=True, contains_answer=contains_answer, blocked=blocked,
        )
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
        self,
        user_id: int,
        point_id: int,
        role: str,
        content: str,
        is_auto: bool,
        contains_answer: bool = False,
        blocked: bool = False,
    ) -> None:
        """Сохраняет сообщение в ChatMessage с пометками для истории 4.4."""
        self.db.add(
            ChatMessage(
                user_id=user_id,
                point_id=point_id,
                role=role,
                content=content,
                is_auto=is_auto,
                contains_answer=contains_answer,
                blocked=blocked,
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