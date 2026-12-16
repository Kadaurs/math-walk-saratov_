/**
 * Карта маршрута (история 1.3).
 * @module screens/map
 */
import { getPoints } from "../api.js";

export async function renderMap(root, opts) {
  const { onOpenPoint, onContinue, onReset, onResults } = opts;

  root.innerHTML = `<div class="card"><p>Загрузка карты...</p></div>`;

  let data;
  try {
    data = await getPoints();
  } catch (e) {
    root.innerHTML = `<div class="card"><p class="error-text">Не удалось загрузить карту.</p></div>`;
    return;
  }

  const { points, current_point, is_completed } = data;

  root.innerHTML = `
    <div class="card">
      <div style="display: flex; justify-content: space-between; align-items: center;">
        <h2 id="map-title">Карта маршрута</h2>
        <div>
          <button id="btn-results" class="btn btn-small btn-ghost">Результаты</button>
          <button id="btn-reset" class="btn btn-small btn-danger">Сбросить</button>
        </div>
      </div>
      
      ${is_completed ? `<div class="success-text" style="margin-bottom: 16px;">Ты прошёл весь маршрут!</div>` : ''}

      <div class="map-grid">
        ${points.map(p => `
          <div class="map-point" data-status="${p.status}" data-order="${p.order}">
            <div style="font-weight: bold;">${p.order}. ${p.title}</div>
            <div style="font-size: 0.9em; color: #666; margin-top: 4px;">
              Статус: ${getStatusText(p.status)}
            </div>
          </div>
        `).join("")}
      </div>

      <div style="margin-top: 24px;">
        ${!is_completed ? `<button id="btn-continue" class="btn btn-success">Продолжить с точки ${current_point}</button>` : ''}
      </div>
    </div>
  `;

  // Обработчики кликов по точкам
  root.querySelectorAll(".map-point").forEach(el => {
    el.addEventListener("click", () => {
      const status = el.dataset.status;
      const order = Number(el.dataset.order);
      if (status === "locked") {
        alert("Сначала пройди предыдущие остановки");
        return;
      }
      onOpenPoint(order);
    });
  });

  const btnContinue = root.querySelector("#btn-continue");
  if (btnContinue) {
    btnContinue.addEventListener("click", () => onContinue(current_point));
  }

  root.querySelector("#btn-results").addEventListener("click", onResults);
  root.querySelector("#btn-reset").addEventListener("click", () => {
    if (confirm("Точно начать заново? Прогресс будет потерян.")) {
      onReset();
    }
  });
}

function getStatusText(status) {
  const map = {
    locked: "Закрыто",
    available: "Доступно",
    solved: "Пройдено",
    solved_with_help: "Пройдено с помощью",
  };
  return map[status] || status;
}