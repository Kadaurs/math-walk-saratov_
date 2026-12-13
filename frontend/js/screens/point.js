/**
 * Экран точки: панорама/текст, рассказ, задача.
 * @module screens/point
 */
import { getPoint, submitAnswer, getSolution } from "../api.js";
import { initPanorama } from "../panorama.js";
import { createSpeakButton, stopSpeech } from "../speech.js";
import { openChat } from "./chat.js";

/**
 * Рендерит точку.
 * @param {HTMLElement} root
 * @param {number} order
 * @param {{
 *   onBack: () => void,
 *   onNext: () => void,
 *   onCompleted: (order:number) => void,
 *   showToast: (msg:string) => void,
 *   yandexKey: string,
 * }} handlers
 */
export async function renderPoint(root, order, handlers) {
  root.innerHTML = `<div class="card"><p>Загрузка точки…</p></div>`;
  let point;
  try {
    point = await getPoint(order);
  } catch (e) {
    const msg = e.status === 403 ? "Сначала пройди предыдущие остановки" : "Не удалось загрузить точку. Проверьте подключение.";
    root.innerHTML = `<div class="card"><p class="error-text">${msg}</p>
      <button id="back" class="btn">К карте</button></div>`;
    root.querySelector("#back").addEventListener("click", () => handlers.onBack());
    return;
  }

  const isSolved = point.status === "solved" || point.status === "solved_with_help";
  let showingText = false;
  let panorama = null;

  root.innerHTML = `
    <div class="card">
      <h2 id="point-title">${point.order}. ${point.title}</h2>
      <div id="panorama-block">
        <div class="panorama-wrap">
          <div id="panorama-container" aria-label="Панорама: ${point.title}"></div>
          <div class="panorama-loading" id="pano-loading">Загрузка панорамы…</div>
        </div>
        <p class="attempts">Покрути панораму мышкой или пальцем.</p>
        <div class="panorama-controls">
          <button class="btn btn-ghost" id="reset-view">Сбросить вид</button>
          <button class="btn btn-ghost" id="show-text">Показать текст вместо панорамы</button>
        </div>
      </div>
      <div id="text-block" class="text-mode hidden" role="region"
           aria-label="Текстовое описание точки: ${point.title}">
        ${point.text_description}
      </div>
      <div style="margin-top:12px" id="story-actions"></div>
      <p id="story-text" style="margin-top:12px">${point.story_text}</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
        <button class="btn" id="to-task">К задаче</button>
        <button class="btn btn-ghost" id="back-to-map">К карте</button>
      </div>
    </div>
    <div class="card" id="task-card">
      <h3>Задача</h3>
      <p>${point.task_text}</p>
      <p class="attempts">Попытка ${point.attempts_count} из 3</p>
      <div id="task-input"></div>
      <div id="task-message" aria-live="polite"></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
        <button class="btn" id="check-btn" disabled>Проверить</button>
        <button class="btn btn-ghost" id="hint-btn">Подсказка</button>
        <button class="btn btn-danger hidden" id="solution-btn">Показать решение по шагам</button>
        <button class="btn btn-success hidden" id="next-btn">Дальше</button>
      </div>
      <div id="solution-block" class="hidden" style="margin-top:12px"></div>
    </div>
  `;

  // Кнопка «Прослушать»
  const storyActions = root.querySelector("#story-actions");
  storyActions.appendChild(createSpeakButton(point.story_text));

  // Панорама
  const panoContainer = root.querySelector("#panorama-container");
  const loading = root.querySelector("#pano-loading");
  window.__YANDEX_MAPS_KEY__ = handlers.yandexKey || "";
  if (!handlers.yandexKey) {
    // Нет ключа — сразу текстовый режим
    loading.classList.add("hidden");
    root.querySelector("#panorama-block").classList.add("hidden");
    root.querySelector("#text-block").classList.remove("hidden");
    showingText = true;
  } else {
    initPanorama(
      panoContainer,
      {
        lat: point.lat,
        lon: point.lon,
        heading: point.initial_heading,
        pitch: point.initial_pitch,
      },
      () => {
        loading.classList.add("hidden");
        root.querySelector("#panorama-block").classList.add("hidden");
        root.querySelector("#text-block").classList.remove("hidden");
        showingText = true;
      }
    )
      .then((viewer) => {
        loading.classList.add("hidden");
        panorama = viewer;
      })
      .catch(() => {
        loading.classList.add("hidden");
        root.querySelector("#panorama-block").classList.add("hidden");
        root.querySelector("#text-block").classList.remove("hidden");
        showingText = true;
      });
  }

  root.querySelector("#reset-view").addEventListener("click", () => panorama?.reset());
  root.querySelector("#show-text").addEventListener("click", () => {
    showingText = !showingText;
    root.querySelector("#panorama-block").classList.toggle("hidden", showingText);
    root.querySelector("#text-block").classList.toggle("hidden", !showingText);
    panorama?.reset();
  });

  root.querySelector("#to-task").addEventListener("click", () => {
    stopSpeech();
    root.querySelector("#task-card").scrollIntoView({ behavior: "smooth" });
  });
  root.querySelector("#back-to-map").addEventListener("click", () => {
    stopSpeech();
    handlers.onBack();
  });
  root.querySelector("#hint-btn").addEventListener("click", () => {
    openChat({ pointOrder: point.order, taskText: point.task_text });
  });

  // UI задачи
  const taskInput = root.querySelector("#task-input");
  const checkBtn = root.querySelector("#check-btn");
  const messageEl = root.querySelector("#task-message");
  const solutionBtn = root.querySelector("#solution-btn");
  const nextBtn = root.querySelector("#next-btn");
  let currentValue = "";

  function buildInput() {
    if (point.task_type === "choice") {
      taskInput.innerHTML = `<ul class="choice-list">
        ${point.answer_options
          .map(
            (opt, i) => `<li><label><input type="radio" name="choice" value="${opt}" id="ch${i}"/>
            <span>${opt}</span></label></li>`
          )
          .join("")}
      </ul>`;
      taskInput.querySelectorAll("input[name=choice]").forEach((inp) => {
        inp.addEventListener("change", () => {
          currentValue = inp.value;
          checkBtn.disabled = false;
        });
      });
    } else {
      taskInput.innerHTML = `<input class="input" id="numeric-input"
        inputmode="numeric" pattern="-?[0-9]*" placeholder="Введи число" />`;
      const inp = taskInput.querySelector("#numeric-input");
      inp.addEventListener("input", () => {
        currentValue = inp.value.trim();
        checkBtn.disabled = currentValue.length === 0;
      });
    }
  }

  async function refreshAfterSolve(status) {
    if (status === "solved" || status === "solved_with_help") {
      messageEl.textContent = status === "solved"
        ? "Решено самостоятельно 🎉"
        : "Точка засчитана как «решено с помощью» ✅";
      messageEl.className = "success-text";
      checkBtn.disabled = true;
      solutionBtn.classList.add("hidden");
      nextBtn.classList.remove("hidden");
      nextBtn.addEventListener("click", () => handlers.onNext());
      handlers.onCompleted(point.order);
    }
  }

  buildInput();
  if (isSolved) {
    await refreshAfterSolve(point.status);
  }

  // Если уже доступна кнопка решения
  if (point.can_show_solution) {
    solutionBtn.classList.remove("hidden");
  }

  checkBtn.addEventListener("click", async () => {
    let value = currentValue;
    if (!value) return;
    if (point.task_type === "numeric") {
      // Очистка лишних символов
      value = value.replace(/\s+/g, "").replace(/[^0-9-]/g, "");
      if (value === "" || value === "-") {
        messageEl.textContent = "Похоже, в поле лишние символы. Введите, пожалуйста, просто число.";
        messageEl.className = "error-text";
        return;
      }
      const num = Number(value);
      if (num < 0) {
        messageEl.textContent = "Подумай, может ли ответ быть отрицательным?";
        messageEl.className = "error-text";
        return;
      }
    }
    try {
      const res = await submitAnswer(point.order, point.task_type === "numeric" ? Number(value) : value);
      messageEl.textContent = res.message;
      messageEl.className = res.correct ? "success-text" : "error-text";
      root.querySelector(".attempts").textContent = `Попытка ${point.attempts_count + (res.correct ? 0 : 1)} из 3`;
      if (res.correct) {
        await refreshAfterSolve(res.status);
      } else {
        point.attempts_count += 1;
        if (res.can_show_solution) solutionBtn.classList.remove("hidden");
      }
    } catch (e) {
      messageEl.textContent = e.message || "Не удалось отправить ответ. Проверьте подключение.";
      messageEl.className = "error-text";
    }
  });

  solutionBtn.addEventListener("click", async () => {
    try {
      const res = await getSolution(point.order);
      const block = root.querySelector("#solution-block");
      block.classList.remove("hidden");
      block.innerHTML = `
        <h4>Решение по шагам</h4>
        <ol>${res.steps.map((s) => `<li>${s}</li>`).join("")}</ol>
        <p><strong>Правильный ответ: ${res.correct_answer}</strong></p>
        <button class="btn btn-success" id="understood">Понятно, дальше</button>
      `;
      block.querySelector("#understood").addEventListener("click", () => handlers.onNext());
      solutionBtn.classList.add("hidden");
      await refreshAfterSolve("solved_with_help");
    } catch (e) {
      messageEl.textContent = e.message || "Не удалось получить решение.";
      messageEl.className = "error-text";
    }
  });
}