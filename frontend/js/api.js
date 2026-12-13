/**
 * Обёртка fetch с обработкой сетевых ошибок и повтором.
 * @module api
 */

const BASE = "";

/**
 * @param {string} url
 * @param {RequestInit} [options]
 * @returns {Promise<any>}
 */
async function request(url, options = {}) {
  const res = await fetch(BASE + url, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let detail = `Ошибка ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  if (res.status === 204) return null;
  return res.json();
}

/** Создать/получить сессию. */
export const createSession = () => request("/api/session", { method: "POST" });

/** Восстановить сессию по коду. */
export const restoreSession = (sessionCode) =>
  request("/api/session/restore", {
    method: "POST",
    body: JSON.stringify({ session_code: sessionCode }),
  });

/** Список точек. */
export const getPoints = () => request("/api/points");

/** Детали точки. */
export const getPoint = (order) => request(`/api/points/${order}`);

/** Отправка ответа. */
export const submitAnswer = (order, answer) =>
  request(`/api/points/${order}/answer`, {
    method: "POST",
    body: JSON.stringify({ answer }),
  });

/** Пошаговое решение. */
export const getSolution = (order) =>
  request(`/api/points/${order}/solution`, { method: "POST" });

/** Сброс прогресса. */
export const resetProgress = () =>
  request("/api/progress/reset", {
    method: "POST",
    body: JSON.stringify({ confirm: true }),
  });

/** История чата. */
export const getChatHistory = (order) => request(`/api/ai/history/${order}`);

/** Отправка сообщения ИИ. */
export const sendChat = (order, message) =>
  request("/api/ai/chat", {
    method: "POST",
    body: JSON.stringify({ point_order: order, message }),
  });

/** Результаты. */
export const getResults = () => request("/api/results");

/** Health. */
export const health = () => request("/api/health");