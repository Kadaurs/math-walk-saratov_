"""Сидирование точек маршрута и системных настроек."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Point, SystemSettings

logger = logging.getLogger(__name__)

SEED_PATH = Path(__file__).parent / "seed" / "points.json"


async def seed_points(db: AsyncSession) -> None:
    """Загружает 10 точек из JSON, если таблица пуста."""
    existing = await db.execute(select(Point).limit(1))
    if existing.scalar_one_or_none() is not None:
        logger.info("Точки уже засеяны, пропускаю.")
        return

    raw = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    for item in raw:
        db.add(
            Point(
                order=item["order"],
                title=item["title"],
                story_text=item["story_text"],
                fact_text=item.get("fact", ""),
                text_description=item["text_description"],
                lat=item["lat"],
                lon=item["lon"],
                initial_heading=item.get("initial_heading", 0.0),
                initial_pitch=item.get("initial_pitch", 0.0),
                task_text=item["task_text"],
                task_type=item.get("task_type", "numeric"),
                correct_answer=item["correct_answer"],
                answer_options=item.get("answer_options", []),
                hints=item["hints"],
            )
        )
    await db.commit()
    logger.info("Засеяно %d точек.", len(raw))


async def seed_system_settings(db: AsyncSession) -> None:
    """Создаёт запись SystemSettings с id=1, если её нет.

    По умолчанию ``is_active=False`` — ученик сразу увидит баннер
    «Сервис подсказок недоступен», пока администратор не настроит API ИИ.
    Поля вводной сказки заполняются текстом и заглушкой аудио.
    """
    existing = await db.get(SystemSettings, 1)
    if existing is not None:
        logger.info("SystemSettings уже созданы, пропускаю.")
        return

    intro_text = (
        "Давным-давно, больше четырёхсот лет назад, на высоком берегу широкой Волги "
        "появилась крепость. Её построили, чтобы охранять торговые пути и защищать "
        "русскую землю. Шли годы, крепость росла, и вокруг неё селились люди. "
        "Так родился город Саратов.\n\n"
        "Саратов рос, строились дома, храмы, театры и музеи. По Волге плыли корабли, "
        "а по улицам ездили трамваи. Город становился всё краше и известнее.\n\n"
        "Сегодня мы отправимся в виртуальную прогулку по центру Саратова. "
        "Нас ждут 10 остановок, математические задачи и удивительные факты. "
        "Вперёд, к приключениям!"
    )
    intro_photos = [
        "/assets/intro/i.png",
        "/assets/intro/i_1.png",
        "/assets/intro/i_2.png",
        "/assets/intro/i_3.png",
        "/assets/intro/2019.png",
    ]

    db.add(
        SystemSettings(
            id=1,
            llm_api_url="",
            llm_api_key="",
            model_id="",
            is_active=False,
            intro_audio_url="/assets/intro/intro.mp3",  # заглушка
            intro_photos=intro_photos,
            intro_text=intro_text,
        )
    )
    await db.commit()
    logger.info("Созданы SystemSettings (is_active=False).")


async def seed_all(db: AsyncSession) -> None:
    """Полное сидирование при старте приложения."""
    await seed_points(db)
    await seed_system_settings(db)