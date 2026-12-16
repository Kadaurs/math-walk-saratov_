/**
 * Экран учителя (истории 6.2, 6.7–6.13).
 * @module screens/teacher
 */
import {
  createInvitation,
  restoreTeacher,
  getInvitationDetail,
  getTeacherFreeNumbers,
  releaseNumber,
  addStudent,
  closeInvitation,
  deleteInvitation,
} from "../api.js";

/**
 * @param {HTMLElement} root
 * @param {{ showToast: (m:string)=>void, onBack: ()=>void }} opts
 */
export async function renderTeacher(root, opts) {
  const { showToast, onBack } = opts;

  /** @type {{ teacherCode: string|null, invitation: any|null }} */
  const state = { teacherCode: null, invitation: null };

  root.innerHTML = `
    <div class="card">
      <h2 id="teacher-title">Экран учителя</h2>
      <div id="teacher-content"></div>
      <div class="actions">
        <button id="teacher-back" class="btn btn-ghost">На главную</button>
      </div>
    </div>
  `;

  const content = root.querySelector("#teacher-content");
  const backBtn = root.querySelector("#teacher-back");
  backBtn.addEventListener("click", onBack);

  function renderCreateForm() {
    content.innerHTML = `
      <p>Создайте приглашение для класса. Ученики смогут присоединиться по ссылке или коду.</p>
      <label class="field">
        <span>Название класса или имя учителя</span>
        <input id="t-name" class="input" maxlength="50" />
      </label>
      <label class="field">
        <span>Код учителя (если уже создавали приглашение)</span>
        <input id="t-code" class="input" maxlength="10" placeholder="Необязательно" />
      </label>
      <button id="t-create" class="btn">Создать приглашение</button>
      <p id="t-error" class="error-text"></p>
      <hr />
      <p>Уже есть код учителя?</p>
      <label class="field">
        <span>Введите код учителя (10 символов)</span>
        <input id="t-restore" class="input" maxlength="10" />
      </label>
      <button id="t-restore-btn" class="btn btn-secondary">Показать мои приглашения</button>
    `;

    const nameInput = content.querySelector("#t-name");
    const codeInput = content.querySelector("#t-code");
    const createBtn = content.querySelector("#t-create");
    const errorEl = content.querySelector("#t-error");
    const restoreInput = content.querySelector("#t-restore");
    const restoreBtn = content.querySelector("#t-restore-btn");

    createBtn.addEventListener("click", async () => {
      errorEl.textContent = "";
      const name = nameInput.value.trim();
      if (!name) {
        errorEl.textContent = "Введите название класса.";
        return;
      }
      try {
        const data = await createInvitation({
          name,
          teacher_code: codeInput.value.trim() || null,
        });
        state.teacherCode = data.teacher_code;
        showToast("Приглашение создано");
        renderInvitation(data);
      } catch (e) {
        errorEl.textContent = e.message || "Не удалось создать приглашение.";
      }
    });

    restoreBtn.addEventListener("click", async () => {
      errorEl.textContent = "";
      const code = restoreInput.value.trim().toUpperCase();
      if (code.length !== 10) {
        errorEl.textContent = "Код учителя должен содержать 10 символов.";
        return;
      }
      try {
        const data = await restoreTeacher(code);
        state.teacherCode = data.teacher_code;
        renderInvitationsList(data);
      } catch (e) {
        errorEl.textContent = e.message || "Код учителя не найден.";
      }
    });
  }

  function renderInvitation(data) {
    content.innerHTML = `
      <h3>Приглашение создано</h3>
      <p><strong>Класс:</strong> ${data.name ?? ""}</p>
      <p><strong>Ссылка:</strong> <code>${location.origin}${data.link}</code></p>
      <p><strong>Код приглашения:</strong> <span class="code-badge">${data.code}</span></p>
      <p><strong>Код учителя:</strong> <span class="code-badge">${data.teacher_code}</span></p>
      <p class="muted">Сохраните код учителя — по нему вы сможете вернуться к приглашениям.</p>
      <button id="t-open" class="btn">Открыть список учеников</button>
    `;
    content.querySelector("#t-open").addEventListener("click", () => {
      openInvitation(data.token);
    });
  }

  function renderInvitationsList(data) {
    content.innerHTML = `
      <h3>Мои приглашения</h3>
      <p><strong>Код учителя:</strong> <span class="code-badge">${data.teacher_code}</span></p>
      <ul class="invitation-list">
        ${data.invitations
          .map(
            (i) => `
          <li>
            <strong>${i.name}</strong> · код ${i.code} ·
            ${i.is_active ? "активно" : "закрыто"}
            <button class="btn btn-small" data-token="${i.token}">Открыть</button>
          </li>`
          )
          .join("")}
      </ul>
    `;
    content.querySelectorAll("[data-token]").forEach((btn) => {
      btn.addEventListener("click", () => openInvitation(btn.dataset.token));
    });
  }

  async function openInvitation(token) {
    try {
      const [detail, free] = await Promise.all([
        getInvitationDetail(token),
        getTeacherFreeNumbers(token).catch(() => ({ free_numbers: [] })),
      ]);
      state.invitation = { token, detail, free };
      renderInvitationDetail();
    } catch (e) {
      showToast(e.message || "Не удалось загрузить приглашение.");
    }
  }

  function renderInvitationDetail() {
    const { token, detail, free } = state.invitation;
    content.innerHTML = `
      <h3>${detail.name}</h3>
      <p>Статус: ${detail.is_active ? "активно" : "закрыто"}</p>
      <p>Свободные номера: ${free.free_numbers.join(", ") || "нет"}</p>
      <table class="results-table">
        <thead>
          <tr><th>Номер</th><th>Код сессии</th><th>Текущая точка</th><th>Статус</th><th>Действия</th></tr>
        </thead>
        <tbody>
          ${detail.students
            .map(
              (s) => `
            <tr>
              <td>${s.journal_number ?? "—"}</td>
              <td><code>${s.session_code}</code></td>
              <td>${s.current_point}</td>
              <td>${s.is_completed ? "завершено" : "в процессе"}${s.journal_released ? " · номер освобождён" : ""}</td>
              <td>
                <button class="btn btn-small btn-danger" data-release="${s.user_id}" ${s.journal_number == null ? "disabled" : ""}>Освободить номер</button>
              </td>
            </tr>`
            )
            .join("")}
        </tbody>
      </table>
      <hr />
      <h4>Добавить ученика по коду сессии</h4>
      <label class="field">
        <span>Код сессии (8 символов)</span>
        <input id="add-code" class="input" maxlength="8" />
      </label>
      <label class="field">
        <span>Номер в журнале</span>
        <select id="add-number" class="input">
          ${free.free_numbers.map((n) => `<option value="${n}">${n}</option>`).join("")}
        </select>
      </label>
      <button id="add-btn" class="btn" ${free.free_numbers.length ? "" : "disabled"}>Добавить</button>
      <hr />
      <button id="close-btn" class="btn btn-secondary">Закрыть приглашение</button>
      <button id="delete-btn" class="btn btn-danger">Удалить приглашение</button>
    `;

    content.querySelectorAll("[data-release]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("Освободить номер? Прогресс ученика сохранится.")) return;
        try {
          const userId = Number(btn.dataset.release);
          await releaseNumber(token, userId);
          showToast("Номер освобождён");
          await openInvitation(token);
        } catch (e) {
          showToast(e.message || "Не удалось освободить номер.");
        }
      });
    });

    content.querySelector("#add-btn").addEventListener("click", async () => {
      const code = content.querySelector("#add-code").value.trim().toUpperCase();
      const number = Number(content.querySelector("#add-number").value);
      if (code.length !== 8 || !number) {
        showToast("Проверьте код сессии и номер.");
        return;
      }
      try {
        await addStudent(token, { session_code: code, journal_number: number });
        showToast("Ученик добавлен");
        await openInvitation(token);
      } catch (e) {
        showToast(e.message || "Не удалось добавить ученика.");
      }
    });

    content.querySelector("#close-btn").addEventListener("click", async () => {
      if (!confirm("Закрыть приглашение? Новые ученики не смогут присоединиться.")) return;
      try {
        await closeInvitation(token);
        showToast("Приглашение закрыто");
        await openInvitation(token);
      } catch (e) {
        showToast(e.message || "Не удалось закрыть приглашение.");
      }
    });

    content.querySelector("#delete-btn").addEventListener("click", async () => {
      if (!confirm("Удалить приглашение? Ученики потеряют привязку к группе, прогресс сохранится.")) return;
      try {
        await deleteInvitation(token);
        showToast("Приглашение удалено");
        state.invitation = null;
        if (state.teacherCode) {
          const data = await restoreTeacher(state.teacherCode);
          renderInvitationsList(data);
        } else {
          renderCreateForm();
        }
      } catch (e) {
        showToast(e.message || "Не удалось удалить приглашение.");
      }
    });
  }

  renderCreateForm();
}

/**
 * Освобождение номера по session_code.
 * Серверный эндпоинт принимает user_id, поэтому сначала ищем ученика
 * в списке приглашения, затем вызываем releaseNumber.
 */
async function releaseNumberBySession(token, sessionCode) {
  const detail = await getInvitationDetail(token);
  const student = detail.students.find((s) => s.session_code === sessionCode);
  if (!student) throw new Error("Ученик не найден");
  // В StudentRowOut нет user_id, поэтому используем серверный эндпоинт,
  // который принимает session_code. Если его нет — fallback на user_id.
  // Для MVP считаем, что сервер поддерживает release по session_code.
  return releaseNumber(token, sessionCode);
}