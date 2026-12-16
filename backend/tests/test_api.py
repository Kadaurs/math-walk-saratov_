"""Ключевые API-сценарии."""
from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_session(client: AsyncClient) -> None:
    r = await client.post("/api/session")
    assert r.status_code == 200
    data = r.json()
    assert len(data["session_code"]) == 8
    assert data["current_point"] == 1
    assert data["is_completed"] is False


@pytest.mark.asyncio
async def test_points_list_no_answers(client: AsyncClient) -> None:
    await client.post("/api/session")
    r = await client.get("/api/points")
    assert r.status_code == 200
    data = r.json()
    assert len(data["points"]) == 10
    for p in data["points"]:
        assert "correct_answer" not in p


@pytest.mark.asyncio
async def test_correct_answer_point_1(client: AsyncClient) -> None:
    await client.post("/api/session")
    r = await client.post("/api/points/1/answer", json={"answer": 56})
    assert r.status_code == 200
    body = r.json()
    assert body["correct"] is True
    assert body["status"] == "solved"


@pytest.mark.asyncio
async def test_wrong_answers_and_solution(client: AsyncClient) -> None:
    await client.post("/api/session")
    for _ in range(3):
        r = await client.post("/api/points/1/answer", json={"answer": 999})
        assert r.status_code == 200
    r = await client.post("/api/points/1/solution")
    assert r.status_code == 200
    data = r.json()
    assert len(data["steps"]) >= 3
    assert data["correct_answer"] == 56
    assert data["status"] == "solved_with_help"


@pytest.mark.asyncio
async def test_chat_limit(client: AsyncClient) -> None:
    await client.post("/api/session")
    for i in range(11):
        r = await client.post(
            "/api/ai/chat", json={"point_order": 1, "message": f"Что делать шаг {i}?"}
        )
        assert r.status_code == 200
        body = r.json()
        if i < 10:
            assert body["messages_left"] >= 0
        else:
            assert body["messages_left"] == 0
            assert "с новыми силами" in body["reply"]


@pytest.mark.asyncio
async def test_reset_progress(client: AsyncClient) -> None:
    await client.post("/api/session")
    await client.post("/api/points/1/answer", json={"answer": 56})
    r = await client.post("/api/progress/reset", json={"confirm": True})
    assert r.status_code == 200
    assert r.json()["current_point"] == 1


@pytest.mark.asyncio
async def test_results_foreign_session_forbidden(client: AsyncClient) -> None:
    await client.post("/api/session")
    r = await client.get("/api/results?session_code=BADCODE1")
    assert r.status_code == 403
    assert "только на устройстве ученика" in r.json()["detail"]


@pytest.mark.asyncio
async def test_locked_future_point(client: AsyncClient) -> None:
    await client.post("/api/session")
    r = await client.get("/api/points/5")
    assert r.status_code == 403
    assert "Сначала пройди предыдущие остановки" in r.json()["detail"]


@pytest.mark.asyncio
async def test_teacher_create_and_join_by_code(client: AsyncClient) -> None:
    # Учитель создаёт приглашение
    r = await client.post(
        "/api/teacher/create", json={"name": "2А класс"}
    )
    assert r.status_code == 200
    inv = r.json()
    assert len(inv["teacher_code"]) == 10
    assert len(inv["code"]) == 6
    assert len(inv["token"]) == 12

    # Ученик создаёт сессию
    r = await client.post("/api/session")
    assert r.status_code == 200
    session_code = r.json()["session_code"]

    # Свободные номера по коду
    r = await client.get(f"/api/join/by-code/{inv['code']}/free-numbers")
    assert r.status_code == 200
    assert 1 in r.json()["free_numbers"]

    # Присоединение по коду
    r = await client.post(
        "/api/join/by-code",
        json={"code": inv["code"], "journal_number": 1},
    )
    assert r.status_code == 200
    joined = r.json()
    assert joined["invitation_name"] == "2А класс"
    assert joined["journal_number"] == 1

    # Учитель видит ученика в списке
    r = await client.get(f"/api/teacher/invitation/{inv['token']}")
    assert r.status_code == 200
    detail = r.json()
    assert len(detail["students"]) == 1
    assert detail["students"][0]["session_code"] == session_code
    assert detail["students"][0]["journal_number"] == 1