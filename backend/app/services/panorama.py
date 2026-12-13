"""Вспомогательный сервис панорам (контракт для фронтенда)."""
from __future__ import annotations

from dataclasses import dataclass

from app.config import get_settings


@dataclass
class PanoramaConfig:
    """Данные для инициализации плеера панорам на клиенте."""

    api_key: str
    lat: float
    lon: float
    heading: float
    pitch: float


def build_panorama_config(lat: float, lon: float, heading: float, pitch: float) -> PanoramaConfig:
    """Собирает конфиг панорамы, ключ берёт из окружения."""
    settings = get_settings()
    return PanoramaConfig(
        api_key=settings.yandex_maps_api_key,
        lat=lat,
        lon=lon,
        heading=heading,
        pitch=pitch,
    )