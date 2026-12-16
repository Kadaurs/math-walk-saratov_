/**
 * Экран входа по приглашению (истории 6.14, 6.15).
 * @module screens/join
 */
import { joinByToken, joinByCode, getFreeNumbersByToken, getFreeNumbersByCode } from "../api.js";
import { rememberSessionCode, saveLocal } from "../session.js";

/**
 * @param {HTMLElement} root
 * @param {{ mode: "token"|"code", token?: string, showToast: (m:string)=>void, onJoined: (s:any)=>void, onBack: ()=>void }} opts
 */
export async function renderJoin(root, opts) {
  const { mode, token, showToast, onJoined, onBack } = opts;

  root.innerHTML = `
    <div class="card">
      <h2 id="join-title">Присоединиться к группе</h2>
      <p>Введите номер в журнале, который выдал учитель, и выберите его из списка свободных.</p>
      ${mode === "code" ? `
        <label class="field">
          <span>Код приглашения (6 символов)</span>
          <input id="join-code" class="input" maxlength="6" autocomplete="off" />
        </label>
      ` : ``}
      <label class="field">
        <span>Номер в журнале</span>
        <select id="join-number" class="input"></select>
      </label>
      <div class="actions">
        <button id="join-submit" class="btn" disabled>Присоединиться</button>
        <button id="join-back" class="btn btn-ghost">Назад</button>
      </div>
      <p id="join-error" class="error-text"></p>
    </div>
  `;

  const codeInput = root.querySelector("#join-code");
  const numberSelect = root.querySelector("#join-number");
  const submitBtn = root.querySelector("#join-submit");
  const backBtn = root.querySelector("#join-back");
  const errorEl = root.querySelector("#join-error");

  async function loadNumbers() {
    try {
      let data;
      if (mode === "token") {
        data = await getFreeNumbersByToken(token);
      } else {
        const code = codeInput.value.trim().toUpperCase();
        if (code.length !== 6) {
          numberSelect.innerHTML = `<option value="">Сначала введите код</option>`;
          submitBtn.disabled = true;
          return;
        }
        data = await getFreeNumbersByCode(code);
      }
      if (!data.free_numbers.length) {
        numberSelect.innerHTML = `<option value="">Все номера заняты</option>`;
        submitBtn.disabled = true;
        errorEl.textContent = "Все номера заняты. Обратитесь к учителю.";
        return;
      }
      numberSelect.innerHTML = data.free_numbers
        .map((n) => `<option value="${n}">${n}</option>`)
        .join("");
      submitBtn.disabled = false;
      errorEl.textContent = "";
    } catch (e) {
      errorEl.textContent = e.message || "Не удалось загрузить номера.";
      submitBtn.disabled = true;
    }
  }

  if (mode === "code") {
    codeInput.addEventListener("input", loadNumbers);
  } else {
    await loadNumbers();
  }

  submitBtn.addEventListener("click", async () => {
    const number = Number(numberSelect.value);
    if (!number) return;
    submitBtn.disabled = true;
    errorEl.textContent = "";
    try {
      let session;
      if (mode === "token") {
        session = await joinByToken(token, number);
      } else {
        session = await joinByCode(codeInput.value.trim().toUpperCase(), number);
      }
      rememberSessionCode(session.session_code);
      saveLocal({
        sessionCode: session.session_code,
        currentPoint: session.current_point,
        isCompleted: session.is_completed,
      });
      showToast(`Вы в группе «${session.invitation_name}», номер ${session.journal_number}`);
      onJoined(session);
    } catch (e) {
      errorEl.textContent = e.message || "Не удалось присоединиться.";
      submitBtn.disabled = false;
    }
  });

  backBtn.addEventListener("click", onBack);
}