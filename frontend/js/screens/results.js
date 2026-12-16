/**
 * Финальный экран и итоги (история 6.1).
 * @module screens/results
 */
import { getResults } from "../api.js";

export async function renderResults(root, opts) {
  const { showToast, onRestart } = opts;

  root.innerHTML = `<div class="card"><p>Загрузка результатов...</p></div>`;

  let res;
  try {
    res = await getResults();
  } catch (e) {
    root.innerHTML = `<div class="card"><p class="error-text">Не удалось загрузить результаты.</p></div>`;
    return;
  }

  root.innerHTML = `
    <div class="card">
      <h2 id="results-title">${res.is_completed ? "Ты прошёл весь маршрут!" : "Твои результаты"}</h2>
      
      ${res.invitation_name ? `
        <div class="info-badge" style="background: #e6f0f7; padding: 8px 12px; border-radius: 8px; margin-bottom: 16px;">
          👨‍🏫 Вы в группе учителя: <strong>${res.invitation_name}</strong>. Ваш номер в журнале: <strong>${res.journal_number}</strong>.
        </div>
      ` : ''}

      <div style="margin: 16px 0;">
        <p><strong>Код сессии:</strong> <span class="code-badge">${res.session_code}</span></p>
        <p style="font-size: 0.9em; color: #666;">Сохраните этот код, чтобы вернуться к результатам на другом устройстве.</p>
      </div>

      <table class="results-table">
        <thead>
          <tr>
            <th>Точка</th>
            <th>Статус</th>
            <th>Попытки</th>
            <th>Подсказки</th>
          </tr>
        </thead>
        <tbody>
          ${res.teacher_table.map(t => `
            <tr>
              <td>${t.order}. ${t.title}</td>
              <td>${getStatusText(t.status)}</td>
              <td>${t.attempts_count}</td>
              <td>${t.hints_used ? "Да" : "Нет"}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>

      <div style="margin-top: 24px; display: flex; gap: 12px; flex-wrap: wrap;">
        <button id="btn-restart" class="btn">Пройти ещё раз</button>
        <button id="btn-map" class="btn btn-ghost">На карту</button>
      </div>
      
      <p class="muted" style="margin-top: 16px; font-size: 0.85em;">${res.privacy_note}</p>
    </div>
  `;

  root.querySelector("#btn-restart").addEventListener("click", onRestart);
  root.querySelector("#btn-map").addEventListener("click", () => {
    // Если есть колбэк на карту, можно вызвать его, но проще просто перезагрузить
    window.location.href = "/";
  });
}

function getStatusText(status) {
  const map = {
    solved: "Самостоятельно",
    solved_with_help: "С помощью",
    locked: "Закрыто",
    available: "В процессе",
  };
  return map[status] || status;
}