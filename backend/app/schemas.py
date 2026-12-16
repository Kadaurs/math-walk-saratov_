"""Pydantic-схемы валидации API."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# Сессия ученика
# ---------------------------------------------------------------------------

class SessionOut(BaseModel):
    """Ответ по сессии ученика.

    ``invitation_name`` и ``journal_number`` заполняются, если ученик
    привязан к приглашению учителя (истории 6.14, 6.15).
    """

    session_code: str
    current_point: int
    is_completed: bool
    invitation_name: str | None = None
    journal_number: int | None = None


class RestoreIn(BaseModel):
    """Входной код сессии для восстановления (история 6.4)."""

    session_code: str = Field(min_length=1, max_length=8)


# ---------------------------------------------------------------------------
# Точки маршрута
# ---------------------------------------------------------------------------

class PointBrief(BaseModel):
    """Краткие данные точки для карты."""

    order: int
    title: str
    lat: float
    lon: float
    status: Literal["locked", "available", "solved", "solved_with_help"]


class PointsListOut(BaseModel):
    """Список 10 точек с прогрессом."""

    points: list[PointBrief]
    current_point: int
    is_completed: bool


class PointDetailOut(BaseModel):
    """Детали точки без правильного ответа.

    ``story_text`` и ``fact_text`` фронтенд показывает только после
    верного ответа (истории 2.1, 2.2). ``task_text`` показывается сразу.
    """

    order: int
    title: str
    story_text: str
    fact_text: str
    text_description: str
    lat: float
    lon: float
    initial_heading: float
    initial_pitch: float
    task_text: str
    task_type: Literal["numeric", "choice"]
    answer_options: list[Any]
    status: Literal["locked", "available", "solved", "solved_with_help"]
    attempts_count: int
    attempts_limit: int = 3
    hints_used: bool
    auto_tutor_triggered: bool
    can_show_solution: bool


# ---------------------------------------------------------------------------
# Ответы и решения
# ---------------------------------------------------------------------------

class AnswerIn(BaseModel):
    """Ответ ученика."""

    answer: int | str


class AnswerOut(BaseModel):
    """Результат проверки ответа."""

    correct: bool
    attempts_left: int
    auto_tutor_triggered: bool
    can_show_solution: bool
    message: str
    status: Literal["available", "solved", "solved_with_help"]


class SolutionOut(BaseModel):
    """Пошаговое решение (история 3.2)."""

    steps: list[str]
    correct_answer: int | str
    status: Literal["solved_with_help"]


# ---------------------------------------------------------------------------
# Сброс прогресса
# ---------------------------------------------------------------------------

class ResetIn(BaseModel):
    """Сброс прогресса."""

    confirm: bool = True


class ResetOut(BaseModel):
    """Результат сброса."""

    ok: bool
    current_point: int
    is_completed: bool


# ---------------------------------------------------------------------------
# ИИ-наставник
# ---------------------------------------------------------------------------

class ChatIn(BaseModel):
    """Сообщение ученика в ИИ-чат."""

    point_order: int = Field(ge=1, le=10)
    message: str = Field(min_length=1, max_length=300)

    @field_validator("message")
    @classmethod
    def strip_message(cls, v: str) -> str:
        """Убирает лишние пробелы по краям."""
        v = v.strip()
        if not v:
            raise ValueError("Сообщение не может быть пустым")
        return v


class ChatMessageOut(BaseModel):
    """Сообщение диалога (история 4.4)."""

    role: Literal["user", "assistant", "system"]
    content: str
    is_auto: bool
    contains_answer: bool = False
    blocked: bool = False
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatOut(BaseModel):
    """Ответ ИИ-наставника."""

    reply: str
    messages_left: int
    auto: bool = False
    history: list[ChatMessageOut] = []


# ---------------------------------------------------------------------------
# Результаты ученика и сводка для учителя
# ---------------------------------------------------------------------------

class TeacherPointRow(BaseModel):
    """Строка сводки по точке."""

    order: int
    title: str
    status: str
    attempts_count: int
    hints_used: bool


class ResultsOut(BaseModel):
    """Итоги ученика (история 6.1).

    ``invitation_name`` и ``journal_number`` заполняются, если ученик
    в группе учителя.
    """

    session_code: str
    total_points: int
    solved_manually: int
    solved_with_help: int
    is_completed: bool
    teacher_table: list[TeacherPointRow]
    privacy_note: str
    invitation_name: str | None = None
    journal_number: int | None = None


# ---------------------------------------------------------------------------
# Health-check
# ---------------------------------------------------------------------------

class HealthOut(BaseModel):
    """Health-check."""

    status: str
    ai_enabled: bool
    yandex_maps_enabled: bool
    is_active: bool = False  # новое: сервис подсказок включён


# ---------------------------------------------------------------------------
# Учитель: приглашения и ученики (Эпик 6)
# ---------------------------------------------------------------------------

class InvitationCreateIn(BaseModel):
    """Создание приглашения (история 6.7).

    ``teacher_code`` опционален: если учитель уже создавал приглашение,
    он передаёт свой код (10 символов), чтобы новое приглашение
    привязалось к тому же учителю.
    """

    name: str = Field(min_length=1, max_length=50)
    teacher_code: str | None = Field(default=None, min_length=10, max_length=10)


class InvitationCreateOut(BaseModel):
    """Ответ на создание приглашения."""

    teacher_code: str
    token: str
    code: str
    link: str


class InvitationBrief(BaseModel):
    """Краткие данные приглашения для списка."""

    id: int
    token: str
    code: str
    name: str
    is_active: bool
    created_at: datetime


class InvitationListOut(BaseModel):
    """Список приглашений учителя (история 6.8)."""

    teacher_code: str
    teacher_name: str
    invitations: list[InvitationBrief]


class PointStatusOut(BaseModel):
    """Статус точки у ученика."""

    status: str
    attempts: int
    hints_used: bool


class StudentRowOut(BaseModel):
    """Строка ученика в списке учителя (история 6.9)."""

    user_id: int
    journal_number: int | None
    session_code: str
    current_point: int
    is_completed: bool
    journal_released: bool = False
    point_statuses: dict[int, PointStatusOut] = {}


class InvitationDetailOut(BaseModel):
    """Детали приглашения со списком учеников."""

    token: str
    name: str
    is_active: bool
    students: list[StudentRowOut]


class FreeNumbersOut(BaseModel):
    """Список свободных номеров в журнале (истории 6.10, 6.11, 6.14)."""

    free_numbers: list[int]
    total: int


class TeacherRestoreIn(BaseModel):
    """Вход по коду учителя (история 6.8)."""

    teacher_code: str = Field(min_length=10, max_length=10)


class ReleaseNumberIn(BaseModel):
    """Освобождение номера (история 6.10)."""

    confirm: bool = True


class ReleaseNumberOut(BaseModel):
    """Результат освобождения номера."""

    ok: bool
    message: str


class AddStudentIn(BaseModel):
    """Добавление ученика по коду сессии (история 6.11)."""

    session_code: str = Field(min_length=8, max_length=8)
    journal_number: int = Field(ge=1, le=30)


class CloseInvitationIn(BaseModel):
    """Закрытие приглашения (история 6.12)."""

    confirm: bool = True


class DeleteInvitationIn(BaseModel):
    """Удаление приглашения (история 6.13)."""

    confirm: bool = True


# ---------------------------------------------------------------------------
# Вход ученика по приглашению (истории 6.14, 6.15)
# ---------------------------------------------------------------------------

class JoinByTokenIn(BaseModel):
    """Вход по ссылке-приглашению (история 6.14)."""

    journal_number: int = Field(ge=1, le=30)


class JoinByCodeIn(BaseModel):
    """Вход по коду приглашения (история 6.15)."""

    code: str = Field(min_length=6, max_length=6)
    journal_number: int = Field(ge=1, le=30)

    @field_validator("code")
    @classmethod
    def strip_code(cls, v: str) -> str:
        """Убирает пробелы и приводит к верхнему регистру."""
        v = v.strip().upper()
        if len(v) != 6:
            raise ValueError("Код приглашения должен содержать 6 символов")
        return v

class IntroOut(BaseModel):
    """Вводная сказка (история 1.1)."""

    text: str
    photos: list[str]
    audio_url: str