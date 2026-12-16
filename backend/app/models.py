"""SQLAlchemy-модели данных."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    """Текущее UTC-время (timezone-aware)."""
    return datetime.now(timezone.utc)


class Teacher(Base):
    """Учитель (история 6.7).

    Учитель не регистрируется: при создании приглашения он получает
    ``teacher_code`` (10 символов), по которому может вернуться к своим
    приглашениям с любого устройства (история 6.8).
    """

    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    teacher_code: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    invitations: Mapped[list[Invitation]] = relationship(
        back_populates="teacher", cascade="all, delete-orphan"
    )


class Invitation(Base):
    """Приглашение учителя (история 6.7).

    Ученик может присоединиться двумя способами:
    - по ссылке ``/join/{token}`` (токен 12 символов);
    - по коду ``code`` (6 символов), который учитель диктует в классе.

    Приглашение можно закрыть (``is_active=False``) — новые ученики
    не смогут присоединиться, старые результаты останутся (история 6.12).
    Удаление приглашения — отдельное действие (история 6.13).
    """

    __tablename__ = "invitations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id", ondelete="CASCADE"))
    token: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    code: Mapped[str] = mapped_column(String(6), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(50))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    teacher: Mapped[Teacher] = relationship(back_populates="invitations")
    users: Mapped[list[User]] = relationship(back_populates="invitation")


class User(Base):
    """Сессия ученика.

    Ученик не вводит имя и фамилию: вместо этого используется
    ``journal_number`` — номер в журнале, который раздаёт учитель
    (или ученик выбирает сам из списка свободных). Это снижает
    чувствительность персональных данных (история 6.3).

    ``session_code`` (8 символов) выдаётся сразу при первом входе
    и позволяет вернуться к экскурсии на другом устройстве
    (история 1.5 / 6.4).
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_code: Mapped[str] = mapped_column(String(8), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    current_point: Mapped[int] = mapped_column(Integer, default=1)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)

    # Привязка к приглашению учителя (может отсутствовать)
    invitation_id: Mapped[int | None] = mapped_column(
        ForeignKey("invitations.id", ondelete="SET NULL"), nullable=True
    )
    journal_number: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Вариант Г: учитель освободил номер — ученик должен увидеть уведомление
    journal_released_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    journal_released_by: Mapped[int | None] = mapped_column(
        ForeignKey("teachers.id", ondelete="SET NULL"), nullable=True
    )
    # Учитель добавил ученика в группу по коду сессии — ученик должен увидеть уведомление
    added_by_teacher_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    progress: Mapped[list[Progress]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    invitation: Mapped[Invitation | None] = relationship(back_populates="users")


class Point(Base):
    """Точка маршрута (сидируется из JSON).

    В MVP 10 точек. У каждой точки есть:
    - ``story_text`` — краеведческая справка (показывается после верного ответа);
    - ``fact_text`` — интересный факт (показывается после верного ответа, отдельно от справки);
    - ``text_description`` — текстовое описание для режима без панорамы;
    - ``task_text`` — текст задачи (показывается до верного ответа).

    Порядок «задача → панорама → справка → факт» реализуется на фронтенде:
    ``story_text`` и ``fact_text`` скрываются, пока ``status`` не станет
    ``solved`` или ``solved_with_help`` (истории 2.1, 2.2).
    """

    __tablename__ = "points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))

    # Контент
    story_text: Mapped[str] = mapped_column(Text)
    fact_text: Mapped[str] = mapped_column(Text, default="")
    text_description: Mapped[str] = mapped_column(Text)

    # Панорама
    lat: Mapped[float] = mapped_column()
    lon: Mapped[float] = mapped_column()
    initial_heading: Mapped[float] = mapped_column(default=0.0)
    initial_pitch: Mapped[float] = mapped_column(default=0.0)

    # Задача
    task_text: Mapped[str] = mapped_column(Text)
    # В MVP используется только "numeric"; "choice" оставлен как задел
    task_type: Mapped[str] = mapped_column(String(16), default="numeric")
    correct_answer: Mapped[Any] = mapped_column(JSON)
    answer_options: Mapped[list[Any]] = mapped_column(JSON, default=list)
    # Шаги пошагового решения (3–5 шагов) для истории 3.2
    hints: Mapped[list[str]] = mapped_column(JSON, default=list)


class Progress(Base):
    """Прогресс ученика по конкретной точке.

    Статусы:
    - ``locked`` — точка ещё не открыта;
    - ``available`` — текущая точка, задача доступна;
    - ``solved`` — решена самостоятельно;
    - ``solved_with_help`` — решена с помощью пошагового решения.
    """

    __tablename__ = "progress"
    __table_args__ = (UniqueConstraint("user_id", "point_id", name="uq_user_point"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    point_id: Mapped[int] = mapped_column(ForeignKey("points.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), default="locked")
    attempts_count: Mapped[int] = mapped_column(Integer, default=0)
    hints_used: Mapped[bool] = mapped_column(Boolean, default=False)
    manual_solved: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_tutor_triggered: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    user: Mapped[User] = relationship(back_populates="progress")


class ChatMessage(Base):
    """Лог диалога с ИИ-наставником (история 4.4).

    Пометки:
    - ``contains_answer`` — ответ содержал правильный числовой ответ
      (по результату пост-фильтра);
    - ``blocked`` — ответ был заблокирован пост-фильтром и заменён
      на безопасный.
    """

    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    point_id: Mapped[int] = mapped_column(ForeignKey("points.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(16))  # user | assistant | system
    content: Mapped[str] = mapped_column(Text)
    is_auto: Mapped[bool] = mapped_column(Boolean, default=False)
    contains_answer: Mapped[bool] = mapped_column(Boolean, default=False)
    blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="messages")


class AIRequestLog(Base):
    """Технический лог обращений к ИИ (история 4.4)."""

    __tablename__ = "ai_request_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    point_id: Mapped[int] = mapped_column(ForeignKey("points.id", ondelete="CASCADE"))
    request_payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    response_payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SystemSettings(Base):
    """Глобальные настройки приложения (история 4.5, 4.7).

    Одна запись с ``id=1``. Сидируется при старте с ``is_active=False``,
    чтобы ученик сразу увидел баннер «Сервис подсказок недоступен»,
    пока администратор не настроит API ИИ.

    Поля вводной сказки (история 1.1):
    - ``intro_audio_url`` — путь к аудиофайлу (пока заглушка);
    - ``intro_photos`` — JSON-массив URL фотографий старого Саратова;
    - ``intro_text`` — текст сказки для субтитров.
    """

    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)

    # Настройки ИИ
    llm_api_url: Mapped[str] = mapped_column(String(200), default="")
    llm_api_key: Mapped[str] = mapped_column(String(200), default="")
    model_id: Mapped[str] = mapped_column(String(100), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)

    # Вводная сказка
    intro_audio_url: Mapped[str] = mapped_column(String(300), default="")
    intro_photos: Mapped[list[str]] = mapped_column(JSON, default=list)
    intro_text: Mapped[str] = mapped_column(Text, default="")