/**
 * Восстановление по коду сессии (история 6.4).
 * @module screens/restore
 */
import { restoreSession } from "../api.js";
import { rememberSessionCode } from "../session.js";

export function renderRestore(root, opts) {
  const { onRestored, onBack, showToast } = opts;

  root.innerHTML = `
    <div class="card">
      <h2 id="restore-title">Восстановление сессии</h2>
      <p>Введите код сессии (8 символов), чтобы вернуться к экскурсии.</p>
      <div class="field">
        <input id="restore-code" class="input" maxlength="8" placeholder="Например: A1B2C3D4" />
      </div>
      <div class="actions" style="display: flex; gap: 12px; margin-top: 16px;">
        <button id="btn-restore-submit" class="btn">Продолжить</button>
        <button id="btn-restore-back" class="btn btn-ghost">Назад</button>
      </div>
      <p id="restore-error" class="error-text"></p>
    </div>
  `;

  const input = root.querySelector("#restore-code");
  const submitBtn = root.querySelector("#btn-restore-submit");
  const backBtn = root.querySelector("#btn-restore-back");
  const errorEl = root.querySelector("#restore-error");

  submitBtn.addEventListener("click", async () => {
    const code = input.value.trim().toUpperCase();
    if (code.length !== 8) {
      errorEl.textContent = "Код должен содержать 8 символов.";
      return;
    }
    submitBtn.disabled = true;
    errorEl.textContent = "";

    try {
      const session = await restoreSession(code);
      rememberSessionCode(session.session_code);
      showToast("Сессия восстановлена!");
      onRestored(session);
    } catch (e) {
      errorEl.textContent = e.message || "Код сессии не найден.";
    } finally {
      submitBtn.disabled = false;
    }
  });

  backBtn.addEventListener("click", onBack);
}