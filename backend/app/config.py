"""Конфигурация приложения: чтение .env через pydantic-settings."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки приложения."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "Математическая прогулка по Саратову"
    database_url: str = "sqlite+aiosqlite:///./math_walk.db"
    session_lifetime_days: int = 30
    cookie_name: str = "mw_session"
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:8000,http://127.0.0.1:8000"

    # ИИ-наставник (OpenAI-совместимый интерфейс)
    ai_api_key: str = ""
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 20.0
    ai_manual_message_limit: int = 10
    ai_history_ui_limit: int = 10

    # Яндекс.Карты (для фронтенда; на бэк отдаём ключ через /api/health)
    yandex_maps_api_key: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        """Список разрешённых origin'ов."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def ai_enabled(self) -> bool:
        """Включён ли реальный провайдер ИИ."""
        return bool(self.ai_api_key)


@lru_cache
def get_settings() -> Settings:
    """Кэшированный синглтон настроек."""
    return Settings()