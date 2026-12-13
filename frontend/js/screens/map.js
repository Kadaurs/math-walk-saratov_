/**
 * Карта маршрута: 8 точек со статусами.
 * @module screens/map
 */
import { getPoints } from "../api.js";

/**
 * Рендерит карту.
 * @param {HTMLElement} root
 * @param {{
 *   onOpenPoint: (order:number) => void,
 *   onContinue: (order:number) => void,
 *   onReset: () => void,
 *   onResults: () => void,
 * }} handlers
 */
export async function renderMap(root, handlers) {
  root.innerHTML = `<div class="card"><h2 id="map-title">Карта маршрута</h2>
    <p>Загрузка…</p></div>`;
  let data;
  try {
    data = await getPoints();
  } catch (e) {
    root.innerHTML = `<div class="card"><h2 id="map-title">Карта маршрута</h2>
      <p class="error-text">Не удалось загрузить маршрут. Проверьте подключение.</p>
      <button class="btn" id="retry">Повторить</button></div>`;
    root.querySelector("#retry").addEventListener("click", () => renderMap(root, handlers));
    return;
  }

  const cards = data.points
    .map((p) => {
      const statusText = {
        locked: "Заблокировано",
        available: "Доступно",
        solved: "Решено",
        solved_with_help: "Решено с помощью",
      }[p.status];
      return `
        <div class="map-point" data-status="${p.status}" data-order="${p.order}"
             tabindex="0" role="button" aria-label="${p.title}, ${statusText}">
          <strong>${p.order}. ${p.title}</strong>
          <div><small>${statusText}</small></div>
        </div>`;
    })
    .join("");

  root.innerHTML = `
    <div class="card">
      <h2 id="map-title">Карта маршрута</h2>
      <p>Открывай точки по порядку. Текущая точка подсвечена.</p>
      <div class="map-grid">${cards}</div>
      <div class="actions" style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
        <button id="continue-current" class="btn btn-success">Продолжить с текущей точки</button>
        <button id="show-results" class="btn btn-secondary">Результаты</button>
        <button id="reset-all" class="btn btn-danger">Сбросить прогресс</button>
      </div>
    </div>
  `;

  const isAnyProgress = data.points.some((p) => p.status !== "locked");
  root.querySelector("#reset-all").disabled = !isAnyProgress;

  root.querySelectorAll(".map-point").forEach((el) => {
    const order = Number(el.dataset.order);
    const status = el.dataset.status;
    const activate = () => {
      if (status === "locked") {
        alert("Сначала пройди предыдущие остановки");
        return;
      }
      handlers.onOpenPoint(order);
    };
    el.addEventListener("click", activate);
    el.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        activate();
      }
    });
  });

  root.querySelector("#continue-current").addEventListener("click", () => {
    handlers.onContinue(data.current_point);
  });
  root.querySelector("#show-results").addEventListener("click", () => handlers.onResults());
  root.querySelector("#reset-all").addEventListener("click", () => {
    if (confirm("Сбросить весь прогресс? Это действие нельзя отменить.")) {
      handlers.onReset();
    }
  });
}