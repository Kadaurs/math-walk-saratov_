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

const screens = {
  welcome: document.getElementById("screen-welcome"),
  map: document.getElementById("screen-map"),
  point: document.getElementById("screen-point"),
  results: document.getElementById("screen-results"),
  restore: document.getElementById("screen-restore"),
};
const toastEl = document.getElementById("toast");

/** @type {{ yandexKey: string, aiEnabled: boolean }} */
const appState = { yandexKey: "", aiEnabled: false };

let soundEnabled = false;

function showToast(message) {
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
    el.classList.toggle("hidden", k !== name);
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
    persistProgress(s.current_point, s.is_completed);
    return s;
  } catch (e) {
    showToast("Нет соединения. Проверьте интернет и нажмите «Повторить».");
    throw e;
  }
}

async function openWelcome() {
  showScreen("welcome");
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
        openPoint(currentPoint);
      } catch {
        /* показано в ensureSession */
      }
    },
    onRestoreSession: () => openRestore(),
  });
}

function openRestore() {
  showScreen("restore");
  renderRestore(screens.restore, {
    onRestored: (s) => {
      if (s.is_completed) {
        openResults();
      } else {
        openMap();
      }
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

function setupSoundToggle() {
  const btn = document.getElementById("sound-toggle");
  btn.addEventListener("click", () => {
    soundEnabled = !soundEnabled;
    btn.setAttribute("aria-pressed", soundEnabled ? "true" : "false");
    btn.textContent = soundEnabled ? "🔊 Звук: вкл." : "🔊 Звук: выкл.";
  });
}

async function bootstrap() {
  setupSoundToggle();

  // Проверка localStorage на повреждённые данные
  const local = loadLocal();
  if (local && local.corrupted) {
    showToast("Сохранённый прогресс повреждён. Начните экскурсию заново.");
  }

  // Пытаемся получить health (для ключа Яндекс.Карт и флага ИИ)
  try {
    const h = await health();
    appState.aiEnabled = h.ai_enabled;
    // Ключ Яндекс.Карт не отдаём клиенту через health,
    // чтобы не светить его в открытом виде; грузим из отдельного эндпоинта при необходимости.
    // Для прототипа читаем из meta-тега, если задан.
    const meta = document.querySelector('meta[name="yandex-maps-key"]');
    if (meta) appState.yandexKey = meta.getAttribute("content") || "";
  } catch {
    showToast("Нет соединения. Проверьте интернет и нажмите «Повторить».");
  }

  // Восстановление сессии
  const code = getSessionCode();
  if (code) {
    try {
      await ensureSession();
    } catch {
      /* noop */
    }
  }

  if (local && !local.corrupted && local.isValid && local.currentPoint >= 1 && local.currentPoint <= 10) {
    openWelcome();
  } else {
    openWelcome();
  }
}

document.addEventListener("DOMContentLoaded", bootstrap);