/**
 * Приветственный экран: сказка, выбор способа входа, восстановление сессии.
 * @module screens/welcome
 */
import { loadLocal } from "../session.js";

const FAIRY_TALE_TEXT = `Давным-давно, в 1590 году, на высоком берегу Волги заложили город Саратов. 
Сначала это была маленькая крепость, чтобы защищать южные земли России. 
Потом Саратов вырос в большой торговый город, где строили каменные дома, 
открывали школы и музеи, театры и парки. Сегодня мы пройдём по самым 
красивым местам этого города и решим математические задачи, которые 
помогут нам лучше узнать историю Саратова. В путь!`;

const FAIRY_TALE_PHOTOS = [
  "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8c/Saratov_1910.jpg/320px-Saratov_1910.jpg",
  "https://upload.wikimedia.org/wikipedia/commons/thumb/9/9d/Saratov_1912.jpg/320px-Saratov_1912.jpg",
  "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3a/Saratov_1914.jpg/320px-Saratov_1914.jpg",
];

/**
 * Рендерит приветствие.
 * @param {HTMLElement} root
 * @param {{
 *   onStart: () => void,
 *   onContinue: (currentPoint:number) => void,
 *   onRestoreSession: () => void,
 * }} handlers
 */
export function renderWelcome(root, handlers) {
  const local = loadLocal();
  const canContinue =
    local && !local.corrupted && local.isValid && local.currentPoint >= 1 && local.currentPoint <= 10;

  root.innerHTML = `
    <div class="card">
      <h2 id="welcome-title">Математическая прогулка по Саратову</h2>

      <div id="fairy-tale-block">
        <div class="photo-slider" id="photo-slider" aria-label="Фотографии старого Саратова">
          ${FAIRY_TALE_PHOTOS.map(
            (src, i) =>
              `<img src="${src}" alt="Старый Саратов, фото ${i + 1}" class="slider-photo ${
                i === 0 ? "active" : ""
              }" loading="lazy" onerror="this.style.display='none'"/>`
          ).join("")}
        </div>
        <div class="slider-controls" style="display:flex;gap:8px;justify-content:center;margin-top:8px">
          <button class="btn btn-ghost" id="fairy-prev">← Назад</button>
          <button class="btn btn-ghost" id="fairy-next">Дальше →</button>
        </div>
        <p id="fairy-text" aria-live="polite">${FAIRY_TALE_TEXT}</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
          <button class="btn" id="listen-fairy">🔊 Прослушать сказку</button>
          <button class="btn btn-ghost" id="skip-fairy">Пропустить сказку</button>
        </div>
        <p class="error-text hidden" id="fairy-audio-error">Озвучивание недоступно. Читайте текст сказки.</p>
      </div>

      <div id="entry-block" class="hidden">
        <h3>Как ты хочешь войти?</h3>
        <div class="actions" style="display:flex;flex-direction:column;gap:8px;margin-top:12px">
          <button class="btn" id="entry-link">🔗 Я по ссылке учителя</button>
          <button class="btn" id="entry-code">🔑 У меня есть код приглашения</button>
          <button class="btn" id="entry-session">🎒 У меня есть код сессии</button>
          <button class="btn btn-success" id="entry-anon">🚶 Пройти без всего</button>
          <button class="btn btn-secondary ${canContinue ? "" : "disabled"}" id="entry-continue" ${canContinue ? "" : "disabled"}>
            ▶️ Продолжить
          </button>
        </div>
        <p style="margin-top:12px"><small>Мы не собираем твои имя и фамилию. Только номер в журнале и код сессии.</small></p>
      </div>
    </div>
  `;

  let photoIndex = 0;
  const photos = root.querySelectorAll(".slider-photo");

  function showPhoto(idx) {
    photoIndex = (idx + photos.length) % photos.length;
    photos.forEach((p, i) => p.classList.toggle("active", i === photoIndex));
  }

  root.querySelector("#fairy-prev").addEventListener("click", () => showPhoto(photoIndex - 1));
  root.querySelector("#fairy-next").addEventListener("click", () => showPhoto(photoIndex + 1));

  root.querySelector("#listen-fairy").addEventListener("click", () => {
    if (!("speechSynthesis" in window)) {
      root.querySelector("#fairy-audio-error").classList.remove("hidden");
      return;
    }
    const utter = new SpeechSynthesisUtterance(FAIRY_TALE_TEXT);
    utter.lang = "ru-RU";
    utter.rate = 0.95;
    speechSynthesis.cancel();
    speechSynthesis.speak(utter);
  });

  root.querySelector("#skip-fairy").addEventListener("click", () => {
    speechSynthesis?.cancel();
    showEntry();
  });

  function showEntry() {
    root.querySelector("#fairy-tale-block").classList.add("hidden");
    root.querySelector("#entry-block").classList.remove("hidden");
  }

  root.querySelector("#entry-link").addEventListener("click", () => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get("token");
    if (token) {
      window.location.href = `/join/${token}`;
    } else {
      alert("Для входа по ссылке учителя перейдите по ссылке из приглашения.");
    }
  });
  root.querySelector("#entry-code").addEventListener("click", () => {
    window.location.href = "/join/code";
  });
  root.querySelector("#entry-session").addEventListener("click", () => {
    handlers.onRestoreSession();
  });
  root.querySelector("#entry-anon").addEventListener("click", () => handlers.onStart());

  const cont = root.querySelector("#entry-continue");
  if (canContinue) {
    cont.addEventListener("click", () => handlers.onContinue(local.currentPoint));
  }
}