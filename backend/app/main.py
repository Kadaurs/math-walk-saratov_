"""Точка входа FastAPI: CORS, статика, роутеры, сидирование."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.routers import ai, points, progress, results, session, tasks
from app.schemas import HealthOut
from app.seed import seed_points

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
        await seed_points(db)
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
app.include_router(points.router)
app.include_router(tasks.router)
app.include_router(progress.router)
app.include_router(ai.router)
app.include_router(results.router)


@app.get("/api/health", response_model=HealthOut)
async def health() -> HealthOut:
    """Проверка работоспособности."""
    return HealthOut(
        status="ok",
        ai_enabled=settings.ai_enabled,
        yandex_maps_enabled=bool(settings.yandex_maps_api_key),
    )


# Раздача фронтенда
if FRONTEND_DIR.exists():
    app.mount(
        "/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css"
    )
    app.mount(
        "/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="js"
    )
    app.mount(
        "/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets"
    )

    @app.get("/")
    async def index() -> FileResponse:
        """Отдаёт index.html."""
        return FileResponse(FRONTEND_DIR / "index.html")
else:
    logger.warning("Каталог frontend не найден: %s", FRONTEND_DIR)