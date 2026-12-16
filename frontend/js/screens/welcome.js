/**
 * Приветственный экран: сказка + выбор способа входа (история 1.1).
 * @module screens/welcome
 */
import { getIntro } from "../api.js";
import { loadLocal } from "../session.js";
import { isSoundEnabled, playAudio } from "../sound.js";

const INTRO_SEEN_KEY = "mw_intro_seen_v1";

function showToast(message) {
  const toast = document.createElement("div");
  toast.className = "toast";
  toast.textContent = message;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 2800);
}

export async function renderWelcome(root, opts) {
  const { onStart, onContinue, onRestoreSession, onJoinByLink, onJoinByCode } = opts;

  root.innerHTML = `<div class="card"><p>Загрузка...</p></div>`;

  let intro;
  try {
    intro = await getIntro();
  } catch {
    intro = { text: "", photos: [], audio_url: "" };
  }

  const seen = localStorage.getItem(INTRO_SEEN_KEY) === "1";
  const hasIntro = intro.text || intro.photos.length || intro.audio_url;

  if (seen || !hasIntro) {
    renderLoginBlock(root, opts);
    return;
  }

  renderStory(root, intro, () => {
    localStorage.setItem(INTRO_SEEN_KEY, "1");
    renderLoginBlock(root, opts);
  });
}

function renderStory(root, intro, onFinish) {
  let photoIndex = 0;

  root.innerHTML = `
    <div class="card">
      <h2 id="welcome-title">Сказка об основании Саратова</h2>
      <div id="intro-photo" class="intro-photo"></div>
      <div id="intro-text" class="intro-text"></div>
      <div class="actions" style="display: flex; gap: 12px; margin-top: 16px; flex-wrap: wrap;">
        ${intro.audio_url ? `<button id="btn-play" class="btn">🔊 Прослушать сказку</button>` : ""}
        <button id="btn-skip" class="btn btn-ghost">Пропустить сказку</button>
      </div>
      <audio id="intro-audio" src="${intro.audio_url}" preload="none"></audio>
    </div>
  `;

  const photoEl = root.querySelector("#intro-photo");
  const textEl = root.querySelector("#intro-text");

  textEl.textContent = intro.text || "";
  textEl.style.whiteSpace = "pre-wrap";

  // Предзагружаем все фото, чтобы переключение было мгновенным
  intro.photos.forEach((src) => {
    const img = new Image();
    img.src = src;
  });

  let imgEl = null;
  if (intro.photos.length) {
    imgEl = document.createElement("img");
    imgEl.alt = "Старый Саратов";
    imgEl.style.width = "100%";
    imgEl.style.height = "100%";
    imgEl.style.objectFit = "cover";
    imgEl.style.display = "block";
    imgEl.style.borderRadius = "12px";
    imgEl.style.transition = "opacity .4s ease";
    imgEl.src = intro.photos[0];
    photoEl.appendChild(imgEl);
  } else {
    photoEl.classList.add("hidden");
  }

  function showPhoto() {
    if (!imgEl) return;
    imgEl.style.opacity = "0";
    setTimeout(() => {
      imgEl.src = intro.photos[photoIndex];
      imgEl.onload = () => {
        imgEl.style.opacity = "1";
      };
    }, 200);
  }

  let photoTimer = null;
  if (intro.photos.length > 1) {
    photoTimer = setInterval(() => {
      photoIndex = (photoIndex + 1) % intro.photos.length;
      showPhoto();
    }, 4000);
  }

  const audioEl = root.querySelector("#intro-audio");
  const playBtn = root.querySelector("#btn-play");

  playBtn?.addEventListener("click", async () => {
    if (!isSoundEnabled()) {
      showToast("Звук выключен. Включите его кнопкой «Звук» в шапке.");
      return;
    }
    await playAudio(audioEl);
  });

  root.querySelector("#btn-skip").addEventListener("click", () => {
    clearInterval(photoTimer);
    audioEl.pause();
    onFinish();
  });

  audioEl.addEventListener("ended", () => {
    clearInterval(photoTimer);
    onFinish();
  });
}

function renderLoginBlock(root, opts) {
  const { onStart, onContinue, onRestoreSession, onJoinByLink, onJoinByCode } = opts;

  root.innerHTML = `
    <div class="card">
      <h2 id="welcome-title">Математическая прогулка по Саратову</h2>
      <p>Пройди 10 точек города, реши задачи и собери карту.</p>
      
      <div class="actions" style="display: flex; flex-direction: column; gap: 12px; margin-top: 20px;">
        <button id="btn-start" class="btn btn-success">Пройти без всего (начать)</button>
        <button id="btn-join-link" class="btn">Я по ссылке учителя</button>
        <button id="btn-join-code" class="btn">У меня есть код приглашения</button>
        <button id="btn-restore" class="btn btn-secondary">У меня есть код сессии</button>
        <button id="btn-continue" class="btn btn-ghost hidden">Продолжить</button>
      </div>

      <p class="muted" style="margin-top: 24px; font-size: 0.9em;">
        Мы не собираем твои имя и фамилию. Только номер в журнале и код сессии.
      </p>
    </div>
  `;

  const btnStart = root.querySelector("#btn-start");
  const btnJoinLink = root.querySelector("#btn-join-link");
  const btnJoinCode = root.querySelector("#btn-join-code");
  const btnRestore = root.querySelector("#btn-restore");
  const btnContinue = root.querySelector("#btn-continue");

  btnStart.addEventListener("click", onStart);
  btnJoinLink.addEventListener("click", () => onJoinByLink(""));
  btnJoinCode.addEventListener("click", onJoinByCode);
  btnRestore.addEventListener("click", onRestoreSession);

  if (onContinue) {
    const saved = loadLocal();
    if (saved && !saved.corrupted && saved.currentPoint) {
      btnContinue.classList.remove("hidden");
      btnContinue.addEventListener("click", () => {
        onContinue(saved.currentPoint);
      });
    }
  }
}