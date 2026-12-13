/**
 * Управление сессией ученика: cookie + localStorage.
 * @module session
 */

const COOKIE_NAME = "mw_session";
const LS_KEY = "mw_progress_v1";

/**
 * Читает cookie по имени.
 * @param {string} name
 * @returns {string|null}
 */
export function readCookie(name) {
  const m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : null;
}

/**
 * Пишет cookie.
 * @param {string} name
 * @param {string} value
 * @param {number} days
 */
export function writeCookie(name, value, days = 30) {
  try {
    const expires = new Date(Date.now() + days * 864e5).toUTCString();
    document.cookie = `${name}=${encodeURIComponent(value)}; expires=${expires}; path=/; SameSite=Lax`;
  } catch (e) {
    console.warn("Cookie недоступны:", e);
  }
}

/**
 * Сохраняет прогресс в localStorage.
 * @param {object} data
 */
export function saveLocal(data) {
  const payload = { ...data, isValid: true, savedAt: Date.now() };
  try {
    localStorage.setItem(LS_KEY, JSON.stringify(payload));
  } catch (e) {
    console.warn("Не удалось сохранить прогресс:", e);
  }
}

/**
 * Читает прогресс из localStorage с валидацией.
 * Повреждённая запись удаляется, возвращается null.
 * @returns {object|null}
 */
export function loadLocal() {
  let raw = null;
  try {
    raw = localStorage.getItem(LS_KEY);
  } catch {
    return null;
  }
  if (!raw) return null;
  try {
    const data = JSON.parse(raw);
    const valid =
      data &&
      data.isValid === true &&
      Number.isInteger(data.currentPoint) &&
      data.currentPoint >= 1 &&
      data.currentPoint <= 10 &&
      typeof data.sessionCode === "string" &&
      data.sessionCode.length === 8;
    if (!valid) {
      localStorage.removeItem(LS_KEY);
      return { corrupted: true };
    }
    return data;
  } catch {
    localStorage.removeItem(LS_KEY);
    return { corrupted: true };
  }
}

/**
 * Удаляет сохранённый прогресс.
 */
export function clearLocal() {
  try {
    localStorage.removeItem(LS_KEY);
  } catch {
    /* noop */
  }
}

/**
 * Возвращает session_code, если он есть в cookie или localStorage.
 * @returns {string|null}
 */
export function getSessionCode() {
  const fromCookie = readCookie(COOKIE_NAME);
  if (fromCookie) return fromCookie;
  const local = loadLocal();
  return local && local.sessionCode ? local.sessionCode : null;
}

/**
 * Запоминает код сессии в cookie и localStorage.
 * @param {string} code
 */
export function rememberSessionCode(code) {
  writeCookie(COOKIE_NAME, code);
  const existing = loadLocal();
  const base = existing && !existing.corrupted ? existing : { currentPoint: 1 };
  saveLocal({ ...base, sessionCode: code });
}

export const SESSION_COOKIE_NAME = COOKIE_NAME;
export const SESSION_LS_KEY = LS_KEY;