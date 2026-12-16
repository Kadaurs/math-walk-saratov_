/**
 * Главный модуль: роутинг экранов и состояние.
 * @module app
 */
import { createSession, resetProgress, health } from "./api.js";
import {
  getSessionCode,
  rememberSessionCode,
  saveLocal,
  loadLocal,
  clearLocal,
} from "./session.js";
import { renderWelcome } from "./screens/welcome.js";
import { renderMap } from "./screens/map.js";
import { renderPoint } from "./screens/point.js";
import { renderResults } from "./screens/results.js";
import { renderRestore } from "./screens/restore.js";
import { renderJoin } from "./screens/join.js";
import { renderTeacher } from "./screens/teacher.js";

const screens = {
  welcome: document.getElementById("screen-welcome"),
  join: document.getElementById("screen-join"),
  map: document.getElementById("screen-map"),
  point: document.getElementById("screen-point"),
  results: document.getElementById("screen-results"),
  restore: document.getElementById("screen-restore"),
  teacher: document.getElementById("screen-teacher"),
};
const toastEl = document.getElementById("toast");
const bannerEl = document.getElementById("service-banner");

/** @type {{ yandexKey: string, aiEnabled: boolean }} */
const appState = { yandexKey: "", aiEnabled: false };

function showToast(message) {
  if (!toastEl) return;
  toastEl.textContent = message;
  toastEl.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => toastEl.classList.add("hidden"), 2800);
}

/**
 * Показывает только один экран.
 * @param {keyof screens} name
 */
function showScreen(name) {
  Object.entries(screens).forEach(([k, el]) => {
    if (el) el.classList.toggle("hidden", k !== name);
  });
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function persistProgress(currentPoint, isCompleted = false) {
  const code = getSessionCode();
  if (!code) return;
  saveLocal({
    sessionCode: code,
    currentPoint,
    isCompleted,
  });
}

async function ensureSession() {
  try {
    const s = await createSession();
    rememberSessionCode(s.session_code);
    // Не перезаписываем currentPoint, если в localStorage уже есть валидное значение
    const local = loadLocal();
    const savedPoint =
      local && !local.corrupted && Number.isInteger(local.currentPoint)
        ? local.currentPoint
        : s.current_point;
    persistProgress(savedPoint, s.is_completed);
    return s;
  } catch (e) {
    showToast("Нет соединения. Проверьте интернет и нажмите «Повторить».");
    throw e;
  }
}

// ---------------------------------------------------------------------------
// Экраны
// ---------------------------------------------------------------------------

function openWelcome() {
  showScreen("welcome");
  const local = loadLocal();
  const savedPoint =
    local && !local.corrupted && Number.isInteger(local.currentPoint)
      ? local.currentPoint
      : null;

  renderWelcome(screens.welcome, {
    onStart: async () => {
      clearLocal();
      try {
        const s = await createSession();
        rememberSessionCode(s.session_code);
        persistProgress(s.current_point, s.is_completed);
        openMap();
      } catch {
        showToast("Не удалось начать экскурсию. Проверьте подключение.");
      }
    },
    onContinue: async (currentPoint) => {
      try {
        await ensureSession();
        openPoint(currentPoint || savedPoint || 1);
      } catch {}
    },
    onRestoreSession: () => openRestore(),
    onJoinByLink: (token) => openJoin("token", token),
    onJoinByCode: () => openJoin("code"),
  });
}

function openJoin(mode, token = "") {
  showScreen("join");
  renderJoin(screens.join, {
    mode,
    token,
    showToast,
    onJoined: (session) => {
      if (session.is_completed) openResults();
      else openMap();
    },
    onBack: () => openWelcome(),
  });
}

function openRestore() {
  showScreen("restore");
  renderRestore(screens.restore, {
    onRestored: (s) => {
      if (s.is_completed) openResults();
      else openMap();
    },
    onBack: () => openWelcome(),
    showToast,
  });
}

async function openMap() {
  showScreen("map");
  await renderMap(screens.map, {
    onOpenPoint: (order) => openPoint(order),
    onContinue: (order) => openPoint(order),
    onReset: async () => {
      try {
        await resetProgress();
        clearLocal();
        const s = await createSession();
        rememberSessionCode(s.session_code);
        persistProgress(s.current_point, false);
        showToast("Прогресс сброшен");
        openWelcome();
      } catch {
        showToast("Не удалось сбросить прогресс.");
      }
    },
    onResults: () => openResults(),
  });
}

async function openPoint(order) {
  showScreen("point");
  await renderPoint(screens.point, order, {
    yandexKey: appState.yandexKey,
    onBack: () => openMap(),
    onNext: () => {
      const next = Math.min(order + 1, 10);
      persistProgress(next, false);
      if (order === 10) openResults();
      else openPoint(next);
    },
    onCompleted: (ord) => {
      persistProgress(Math.min(ord + 1, 10), ord === 10);
    },
    showToast,
  });
}

async function openResults() {
  showScreen("results");
  await renderResults(screens.results, {
    showToast,
    onRestart: async () => {
      try {
        await resetProgress();
        clearLocal();
        const s = await createSession();
        rememberSessionCode(s.session_code);
        persistProgress(s.current_point, false);
        openWelcome();
      } catch {
        showToast("Не удалось сбросить прогресс.");
      }
    },
  });
}

function openTeacher() {
  showScreen("teacher");
  renderTeacher(screens.teacher, {
    showToast,
    onBack: () => openWelcome(),
  });
}

// ---------------------------------------------------------------------------
// Инициализация
// ---------------------------------------------------------------------------

import { isSoundEnabled, setSoundEnabled, onSoundChange } from "./sound.js";

function applySoundButton(btn) {
  const on = isSoundEnabled();
  btn.setAttribute("aria-pressed", on ? "true" : "false");
  btn.textContent = on ? "🔊 Звук: вкл." : "🔊 Звук: выкл.";
}

function setupSoundToggle() {
  const btn = document.getElementById("sound-toggle");
  if (!btn) return;
  applySoundButton(btn);
  btn.addEventListener("click", () => {
    setSoundEnabled(!isSoundEnabled());
  });
  onSoundChange(() => applySoundButton(btn));
}

function setupTeacherLink() {
  const btn = document.getElementById("teacher-link");
  if (btn) btn.addEventListener("click", openTeacher);
}

async function bootstrap() {
  setupSoundToggle();
  setupTeacherLink();

  // Проверка localStorage на повреждённые данные
  const local = loadLocal();
  if (local && local.corrupted) {
    showToast("Сохранённый прогресс повреждён. Начните экскурсию заново.");
  }

  // Health-check: баннер и ключ Яндекс.Карт
  try {
    const h = await health();
    appState.aiEnabled = h.ai_enabled;
    if (bannerEl && !h.is_active) {
      bannerEl.classList.remove("hidden");
    }
    const meta = document.querySelector('meta[name="yandex-maps-key"]');
    if (meta) appState.yandexKey = meta.getAttribute("content") || "";
    // Прокидываем ключ в window для panorama.js
    window.__YANDEX_MAPS_KEY__ = appState.yandexKey;
  } catch {
    showToast("Нет соединения. Проверьте интернет и нажмите «Повторить».");
  }

  // Восстановление сессии по cookie
  const code = getSessionCode();
  if (code) {
    try {
      await ensureSession();
    } catch {
      /* noop */
    }
  }

  // Роутинг по URL
  const path = window.location.pathname;
  if (path.startsWith("/join/")) {
    const token = path.split("/")[2] || "";
    if (token && token !== "code") {
      openJoin("token", token);
    } else {
      openJoin("code");
    }
  } else if (path === "/teacher") {
    openTeacher();
  } else {
    openWelcome();
  }
}

document.addEventListener("DOMContentLoaded", bootstrap);