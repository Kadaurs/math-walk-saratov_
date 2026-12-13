"""Сидирование точек маршрута из JSON."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Point

logger = logging.getLogger(__name__)

SEED_PATH = Path(__file__).parent / "seed" / "points.json"


async def seed_points(db: AsyncSession) -> None:
    """Загружает точки из JSON, если таблица пуста."""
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
                text_description=item["text_description"],
                lat=item["lat"],
                lon=item["lon"],
                initial_heading=item.get("initial_heading", 0.0),
                initial_pitch=item.get("initial_pitch", 0.0),
                task_text=item["task_text"],
                task_type=item["task_type"],
                correct_answer=item["correct_answer"],
                answer_options=item.get("answer_options", []),
                hints=item["hints"],
            )
        )
    await db.commit()
    logger.info("Засеяно %d точек.", len(raw))