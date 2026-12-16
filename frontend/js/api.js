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

// ---------------------------------------------------------------------------
// Сессия и точки
// ---------------------------------------------------------------------------

/** Создать/получить сессию. */
export const createSession = () => request("/api/session", { method: "POST" });

/** Восстановить сессию по коду. */
export const restoreSession = (sessionCode) =>
  request("/api/session/restore", {
    method: "POST",
    body: JSON.stringify({ session_code: sessionCode }),
  });

/** Вводная сказка. */
export const getIntro = () => request("/api/intro");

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

// ---------------------------------------------------------------------------
// ИИ-наставник
// ---------------------------------------------------------------------------

/** История чата. */
export const getChatHistory = (order) => request(`/api/ai/history/${order}`);

/** Отправка сообщения ИИ. */
export const sendChat = (order, message) =>
  request("/api/ai/chat", {
    method: "POST",
    body: JSON.stringify({ point_order: order, message }),
  });

// ---------------------------------------------------------------------------
// Результаты и health
// ---------------------------------------------------------------------------

/** Результаты. */
export const getResults = () => request("/api/results");

/** Health. */
export const health = () => request("/api/health");

// ---------------------------------------------------------------------------
// Вход по приглашению (истории 6.14, 6.15)
// ---------------------------------------------------------------------------

/** Свободные номера по токену приглашения. */
export const getFreeNumbersByToken = (token) =>
  request(`/api/join/${token}/free-numbers`);

/** Свободные номера по коду приглашения. */
export const getFreeNumbersByCode = (code) =>
  request(`/api/join/by-code/${encodeURIComponent(code)}/free-numbers`);

/** Присоединиться по токену. */
export const joinByToken = (token, journalNumber) =>
  request(`/api/join/${token}`, {
    method: "POST",
    body: JSON.stringify({ journal_number: journalNumber }),
  });

/** Присоединиться по коду. */
export const joinByCode = (code, journalNumber) =>
  request("/api/join/by-code", {
    method: "POST",
    body: JSON.stringify({ code, journal_number: journalNumber }),
  });

// ---------------------------------------------------------------------------
// Учитель (Эпик 6)
// ---------------------------------------------------------------------------

/** Создать приглашение. */
export const createInvitation = ({ name, teacher_code }) =>
  request("/api/teacher/create", {
    method: "POST",
    body: JSON.stringify({ name, teacher_code: teacher_code || null }),
  });

/** Вернуть учителя к приглашениям по коду. */
export const restoreTeacher = (teacherCode) =>
  request("/api/teacher/restore", {
    method: "POST",
    body: JSON.stringify({ teacher_code: teacherCode }),
  });

/** Детали приглашения (список учеников). */
export const getInvitationDetail = (token) =>
  request(`/api/teacher/invitation/${token}`);

/** Свободные номера для UI учителя. */
export const getTeacherFreeNumbers = (token) =>
  request(`/api/teacher/invitation/${token}/free-numbers`);

/** Освободить номер ученика по user_id. */
export const releaseNumber = (token, userId) =>
  request(`/api/teacher/invitation/${token}/release/${userId}`, {
    method: "POST",
    body: JSON.stringify({ confirm: true }),
  });

/** Добавить ученика по коду сессии. */
export const addStudent = (token, { session_code, journal_number }) =>
  request(`/api/teacher/invitation/${token}/add`, {
    method: "POST",
    body: JSON.stringify({ session_code, journal_number }),
  });

/** Закрыть приглашение. */
export const closeInvitation = (token) =>
  request(`/api/teacher/invitation/${token}/close`, {
    method: "POST",
    body: JSON.stringify({ confirm: true }),
  });

/** Удалить приглашение. */
export const deleteInvitation = (token) =>
  request(`/api/teacher/invitation/${token}/delete`, {
    method: "POST",
    body: JSON.stringify({ confirm: true }),
  });

