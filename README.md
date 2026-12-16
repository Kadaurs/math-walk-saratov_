# Математическая прогулка по Саратову

Образовательная экскурсия по 8 точкам Саратова с математическими задачами
для 2 класса и ИИ-наставником.

## Стек

**Backend:** Python 3.11+, FastAPI (async), SQLAlchemy 2.x (async) + SQLite (aiosqlite),
Pydantic v2, httpx, python-dotenv, uvicorn.

**Frontend:** чистый JavaScript (ES2022, модули), HTML5 + CSS3 (mobile-first).
React/Vite сознательно не используются: проект маленький, статика раздаётся тем же
FastAPI, не нужна сборка — запуск одной командой.

## Запуск (локально)
http://localhost:8000/
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --app-dir backend --host 127.0.0.1 --port 8000