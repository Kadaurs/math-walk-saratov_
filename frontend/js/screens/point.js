/**
 * Экран точки: задача → панорама → справка → факт.
 * @module screens/point
 */
import { getPoint, submitAnswer, getSolution } from "../api.js";
import { initPanorama } from "../panorama.js";
import { openChat } from "./chat.js";
import { speak } from "../sound.js";
/**
 * @param {HTMLElement} root
 * @param {number} order
 * @param {{ yandexKey: string, onBack: ()=>void, onNext: ()=>void, onCompleted: (ord:number)=>void, showToast: (m:string)=>void }} opts
 */
export async function renderPoint(root, order, opts) {
  const { onBack, onNext, onCompleted, showToast } = opts;

  root.innerHTML = `<div class="card"><p>Загрузка...</p></div>`;
  let point;
  try {
    point = await getPoint(order);
  } catch (e) {
    showToast(e.message || "Не удалось загрузить точку.");
    onBack();
    return;
  }

  const isPassed = point.status === "solved" || point.status === "solved_with_help";

  root.innerHTML = `
    <div class="card">
      <div class="point-header">
        <h2 id="point-title">${point.order}. ${point.title}</h2>
        <span class="status-badge status-${point.status}">${getStatusText(point.status)}</span>
      </div>

      <div id="task-block" class="${isPassed ? 'hidden' : ''}">
        <div class="task-text">${point.task_text}</div>
        <div class="task-input-group">
          <input type="number" id="answer-input" class="input" placeholder="Введите число" />
          <button id="submit-answer" class="btn">Проверить</button>
        </div>
        <p id="task-feedback" class="feedback-text"></p>
        <div class="task-actions">
          <button id="show-chat" class="btn btn-ghost">Подсказка (ИИ)</button>
          <button id="show-solution" class="btn btn-secondary ${point.can_show_solution ? '' : 'hidden'}">Показать решение по шагам</button>
        </div>
        <div id="solution-block" class="hidden text-mode"></div>
      </div>

      <div id="story-block" class="${isPassed ? '' : 'hidden'}">
        <div class="panorama-wrap">
          <div id="panorama-container"></div>
          <div id="panorama-loading" class="panorama-loading">Загрузка панорамы...</div>
        </div>
        <div class="panorama-controls">
          <button id="reset-view" class="btn btn-small">Сбросить вид</button>
          <button id="text-mode-btn" class="btn btn-small btn-secondary">Показать текст вместо панорамы</button>
        </div>
        <div id="text-mode-block" class="text-mode hidden">
          ${point.text_description}
        </div>

        <div class="story-content">
          <h3>Краеведческая справка</h3>
          <p>${point.story_text}</p>
          <button id="speak-story" class="btn btn-small btn-ghost">🔊 Прослушать</button>

          <h3>Интересный факт</h3>
          <p>${point.fact_text}</p>
        </div>
      </div>

      <div class="nav-actions">
        <button id="btn-back" class="btn btn-ghost">← К карте</button>
        <button id="btn-next" class="btn ${isPassed ? '' : 'hidden'}">
          ${point.order === 10 ? 'Завершить' : 'Дальше →'}
        </button>
      </div>
    </div>
  `;

  const answerInput = root.querySelector("#answer-input");
  const submitBtn = root.querySelector("#submit-answer");
  const feedbackEl = root.querySelector("#task-feedback");
  const solutionBtn = root.querySelector("#show-solution");
  const solutionBlock = root.querySelector("#solution-block");
  const taskBlock = root.querySelector("#task-block");
  const storyBlock = root.querySelector("#story-block");
  const nextBtn = root.querySelector("#btn-next");

  if (isPassed) {
    initPanoramaBlock();
  }

  submitBtn.addEventListener("click", async () => {
    const answer = answerInput.value.trim();
    if (!answer) return;
    submitBtn.disabled = true;
    feedbackEl.textContent = "Проверяем...";

    try {
      const res = await submitAnswer(point.order, Number(answer));
      if (res.correct) {
        feedbackEl.className = "feedback-text success-text";
        feedbackEl.textContent = "Молодец! Ответ верный.";
        taskBlock.classList.add("hidden");
        storyBlock.classList.remove("hidden");
        nextBtn.classList.remove("hidden");
        initPanoramaBlock();
        onCompleted(point.order);
      } else {
        feedbackEl.className = "feedback-text error-text";
        feedbackEl.textContent = res.message || "Ответ неверный. Попробуйте ещё раз.";
        if (res.can_show_solution) {
          solutionBtn.classList.remove("hidden");
        }
        if (res.auto_tutor_triggered) {
          openChatWindow();
        }
      }
    } catch (e) {
      feedbackEl.className = "feedback-text error-text";
      feedbackEl.textContent = e.message;
    } finally {
      submitBtn.disabled = false;
    }
  });

  solutionBtn.addEventListener("click", async () => {
    try {
      const sol = await getSolution(point.order);
      solutionBtn.classList.add("hidden");
      solutionBlock.innerHTML = `<h3>Решение по шагам:</h3><ol>${sol.steps.map(s => `<li>${s}</li>`).join("")}</ol>
        <p><strong>Ответ: ${sol.correct_answer}</strong></p>`;
      solutionBlock.classList.remove("hidden");

      taskBlock.classList.add("hidden");
      storyBlock.classList.remove("hidden");
      nextBtn.classList.remove("hidden");
      initPanoramaBlock();
      onCompleted(point.order);
    } catch (e) {
      showToast(e.message);
    }
  });

  let panoramaInstance = null;

  async function initPanoramaBlock() {
    const panoContainer = root.querySelector("#panorama-container");
    const loadingEl = root.querySelector("#panorama-loading");
    const textModeBlock = root.querySelector("#text-mode-block");

    const coords = {
      lat: point.lat,
      lon: point.lon,
      heading: point.initial_heading,
      pitch: point.initial_pitch,
    };

    try {
      panoramaInstance = await initPanorama(panoContainer, coords, () => {
        loadingEl.classList.add("hidden");
        textModeBlock.classList.remove("hidden");
        panoContainer.classList.add("hidden");
      });
      loadingEl.classList.add("hidden");
    } catch (e) {
      loadingEl.classList.add("hidden");
      textModeBlock.classList.remove("hidden");
    }
  }

  root.querySelector("#reset-view")?.addEventListener("click", () => {
    if (panoramaInstance && panoramaInstance.reset) {
      panoramaInstance.reset();
    }
  });

  root.querySelector("#text-mode-btn")?.addEventListener("click", () => {
    const textModeBlock = root.querySelector("#text-mode-block");
    const panoContainer = root.querySelector("#panorama-container");
    textModeBlock.classList.toggle("hidden");
    panoContainer.classList.toggle("hidden");
  });

  root.querySelector("#speak-story")?.addEventListener("click", () => {
    const ok = speak(point.story_text);
    if (!ok) {
      showToast("Звук выключен или озвучивание недоступно.");
    }
  });

  function openChatWindow() {
    openChat({
      pointOrder: point.order,
      taskText: point.task_text,
    });
  }

  root.querySelector("#show-chat")?.addEventListener("click", openChatWindow);

  root.querySelector("#btn-back").addEventListener("click", onBack);
  nextBtn.addEventListener("click", onNext);
}

function getStatusText(status) {
  const map = {
    locked: "Закрыто",
    available: "Доступно",
    solved: "Решено",
    solved_with_help: "Решено с помощью",
  };
  return map[status] || status;
}