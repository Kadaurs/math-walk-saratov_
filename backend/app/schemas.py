"""Pydantic-схемы валидации API."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SessionOut(BaseModel):
    """Ответ по сессии."""

    session_code: str
    current_point: int
    is_completed: bool


class RestoreIn(BaseModel):
    """Входной код сессии для восстановления."""

    session_code: str = Field(min_length=1, max_length=8)


class PointBrief(BaseModel):
    """Краткие данные точки для карты."""

    order: int
    title: str
    lat: float
    lon: float
    status: Literal["locked", "available", "solved", "solved_with_help"]


class PointsListOut(BaseModel):
    """Список точек с прогрессом."""

    points: list[PointBrief]
    current_point: int
    is_completed: bool


class PointDetailOut(BaseModel):
    """Детали точки без правильного ответа."""

    order: int
    title: str
    story_text: str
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
    """Пошаговое решение."""

    steps: list[str]
    correct_answer: int | str
    status: Literal["solved_with_help"]


class ResetIn(BaseModel):
    """Сброс прогресса."""

    confirm: bool = True


class ResetOut(BaseModel):
    """Результат сброса."""

    ok: bool
    current_point: int
    is_completed: bool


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
    """Сообщение диалога."""

    role: Literal["user", "assistant", "system"]
    content: str
    is_auto: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatOut(BaseModel):
    """Ответ ИИ-наставника."""

    reply: str
    messages_left: int
    auto: bool = False
    history: list[ChatMessageOut] = []


class TeacherPointRow(BaseModel):
    """Строка сводки для учителя."""

    order: int
    title: str
    status: str
    attempts_count: int
    hints_used: bool


class ResultsOut(BaseModel):
    """Итоги и сводка."""

    session_code: str
    total_points: int
    solved_manually: int
    solved_with_help: int
    is_completed: bool
    teacher_table: list[TeacherPointRow]
    privacy_note: str


class HealthOut(BaseModel):
    """Health-check."""

    status: str
    ai_enabled: bool
    yandex_maps_enabled: bool