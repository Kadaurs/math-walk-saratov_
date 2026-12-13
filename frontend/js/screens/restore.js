/**
 * Экран восстановления сессии по коду (история 1.5 / 6.4).
 * @module screens/restore
 */
import { restoreSession } from "../api.js";
import { rememberSessionCode, saveLocal } from "../session.js";

export function renderRestore(root, handlers) {
  root.innerHTML = `
    <div class="card">
      <h2 id="restore-title">Восстановление экскурсии</h2>
      <p>Введите код сессии из 8 символов, чтобы вернуться к своей экскурсии.</p>
      <label for="session-code-input" class="sr-only">Код сессии (8 символов)</label>
      <input id="session-code-input" class="input" maxlength="8" autocomplete="off"
             placeholder="A1B2C3D4" style="text-transform:uppercase" />
      <p class="error-text hidden" id="restore-error"></p>
      <div class="actions" style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
        <button id="restore-continue" class="btn btn-success" disabled>Продолжить экскурсию</button>
        <button id="restore-back" class="btn btn-ghost">Назад</button>
      </div>
      <p style="margin-top:12px">
        <small><a href="/teacher/restore">Я учитель, вернуться на экран учителя</a></small><br/>
        <small><a href="#" id="restore-start-new">Я ученик, начать заново</a></small>
      </p>
    </div>
  `;

  const input = root.querySelector("#session-code-input");
  const errorEl = root.querySelector("#restore-error");
  const continueBtn = root.querySelector("#restore-continue");

  input.addEventListener("input", () => {
    input.value = input.value.toUpperCase().replace(/[^A-Z0-9]/g, "");
    continueBtn.disabled = input.value.length !== 8;
    errorEl.classList.add("hidden");
  });

  continueBtn.addEventListener("click", async () => {
    const code = input.value.trim();
    if (code.length !== 8) {
      errorEl.textContent = "Код сессии должен состоять из 8 символов.";
      errorEl.classList.remove("hidden");
      return;
    }
    try {
      const s = await restoreSession(code);
      rememberSessionCode(s.session_code);
      saveLocal({
        sessionCode: s.session_code,
        currentPoint: s.current_point,
        isCompleted: s.is_completed,
      });
      handlers.onRestored(s);
    } catch (e) {
      errorEl.textContent = e.message || "Код сессии не найден. Проверьте код и попробуйте снова.";
      errorEl.classList.remove("hidden");
    }
  });

  root.querySelector("#restore-back").addEventListener("click", () => handlers.onBack());
  root.querySelector("#restore-start-new").addEventListener("click", (ev) => {
    ev.preventDefault();
    handlers.onBack();
  });
}