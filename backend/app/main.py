"""Точка входа FastAPI: CORS, статика, роутеры, сидирование."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import SessionLocal, get_db, init_db
from app.models import SystemSettings
from app.routers import ai, join, points, progress, results, session, tasks, teacher
from app.schemas import HealthOut, IntroOut
from app.seed import seed_all

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Инициализация БД и сидирование при старте."""
    await init_db()
    async with SessionLocal() as db:  # type: AsyncSession
        await seed_all(db)
    logger.info("Приложение готово.")
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(session.router)
app.include_router(join.router)
app.include_router(points.router)
app.include_router(tasks.router)
app.include_router(progress.router)
app.include_router(ai.router)
app.include_router(results.router)
app.include_router(teacher.router)


@app.get("/api/health", response_model=HealthOut)
async def health(db: AsyncSession = Depends(get_db)) -> HealthOut:
    """Проверка работоспособности и статуса сервиса подсказок."""
    settings_row = await db.get(SystemSettings, 1)
    is_active = bool(settings_row and settings_row.is_active) or settings.ai_enabled
    return HealthOut(
        status="ok",
        ai_enabled=settings.ai_enabled,
        yandex_maps_enabled=bool(settings.yandex_maps_api_key),
        is_active=is_active,
    )

@app.get("/api/intro", response_model=IntroOut)
async def intro(db: AsyncSession = Depends(get_db)) -> IntroOut:
    """Вводная сказка: текст, фоторяд, аудио-заглушка."""
    row = await db.get(SystemSettings, 1)
    if row is None:
        return IntroOut(text="", photos=[], audio_url="")
    return IntroOut(
        text=row.intro_text or "",
        photos=list(row.intro_photos or []),
        audio_url=row.intro_audio_url or "",
    )

# Раздача фронтенда
if FRONTEND_DIR.exists():
    app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css")
    app.mount("/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="js")
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")

    # Главная страница
    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html")

    # Ловушка для SPA: любые другие GET-запросы (например /join/... или /teacher)
    # отдают index.html, чтобы роутингом занимался JavaScript
    @app.get("/{full_path:path}")
    async def catch_all(full_path: str) -> FileResponse:
        # Если запрос начинается с api/ и не был пойман выше — это 404 API
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        return FileResponse(FRONTEND_DIR / "index.html")
else:
    logger.warning("Каталог frontend не найден: %s", FRONTEND_DIR)