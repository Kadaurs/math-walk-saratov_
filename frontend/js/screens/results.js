/**
 * Финальный экран и сводка для учителя.
 * @module screens/results
 */
import { getResults } from "../api.js";

/**
 * Рендерит результаты.
 * @param {HTMLElement} root
 * @param {{ onRestart: () => void, showToast: (m:string)=>void }} handlers
 */
export async function renderResults(root, handlers) {
  root.innerHTML = `<div class="card"><p>Загрузка результатов…</p></div>`;
  let data;
  try {
    data = await getResults();
  } catch (e) {
    root.innerHTML = `<div class="card">
      <p class="error-text">${e.message || "Не удалось загрузить результаты."}</p>
      <button id="retry" class="btn">Повторить</button>
    </div>`;
    root.querySelector("#retry").addEventListener("click", () => renderResults(root, handlers));
    return;
  }

  const rows = data.teacher_table
    .map(
      (r) => `<tr>
        <td>${r.order}</td>
        <td>${r.title}</td>
        <td>${translateStatus(r.status)}</td>
        <td>${r.attempts_count}</td>
        <td>${r.hints_used ? "Да" : "Нет"}</td>
      </tr>`
    )
    .join("");

  root.innerHTML = `
    <div class="card">
      <h2 id="results-title">Результаты экскурсии</h2>
      <p>Решено самостоятельно: <strong>${data.solved_manually}</strong> из ${data.total_points}</p>
      <p>Решено с помощью: <strong>${data.solved_with_help}</strong></p>
      <p>Статус: <strong>${data.is_completed ? "Экскурсия завершена" : "В процессе"}</strong></p>
      <div class="copy-row">
        <span>Код сессии:</span>
        <span class="code-badge">${data.session_code}</span>
        <button class="btn btn-ghost" id="copy-code">Скопировать</button>
      </div>
      <p style="margin-top:12px"><small>${data.privacy_note}</small></p>
      <p><small>Учитель может открыть эту страницу с кодом только на устройстве ученика.
      На другом устройстве появится сообщение: «Результаты доступны только на устройстве ученика».</small></p>
    </div>
    <div class="card">
      <h3>Сводка для учителя</h3>
      <table class="results-table">
        <thead><tr><th>№</th><th>Точка</th><th>Статус</th><th>Попытки</th><th>Подсказки</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
      <button class="btn btn-danger" id="restart" style="margin-top:12px">Начать заново</button>
    </div>
  `;

  root.querySelector("#copy-code").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(data.session_code);
      handlers.showToast("Код скопирован");
    } catch {
      handlers.showToast("Не удалось скопировать");
    }
  });
  root.querySelector("#restart").addEventListener("click", () => {
    if (confirm("Начать экскурсию заново? Весь прогресс будет сброшен.")) {
      handlers.onRestart();
    }
  });
}

function translateStatus(s) {
  return {
    locked: "Заблокировано",
    available: "В процессе",
    solved: "Решено самостоятельно",
    solved_with_help: "Решено с помощью",
  }[s] || s;
}