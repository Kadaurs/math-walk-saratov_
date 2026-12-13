/**
 * Окно ИИ-наставника.
 * @module screens/chat
 */
import { sendChat, getChatHistory } from "../api.js";

const QUICK = [
  "Я не понимаю условие",
  "Как это считать?",
  "Дай подсказку",
];

/**
 * Открывает чат.
 * @param {{pointOrder:number, taskText:string}} ctx
 */
export async function openChat(ctx) {
  let existing = document.getElementById("chat-window");
  if (existing) existing.remove();

  const win = document.createElement("section");
  win.id = "chat-window";
  win.className = "chat-window";
  win.setAttribute("role", "dialog");
  win.setAttribute("aria-label", "ИИ-наставник");
  win.innerHTML = `
    <div class="chat-header">
      <strong>ИИ-наставник</strong>
      <button class="btn btn-ghost" id="chat-close" aria-label="Закрыть чат">✕</button>
    </div>
    <div class="chat-messages" id="chat-messages" aria-live="polite"></div>
    <div class="quick-buttons" id="chat-quick"></div>
    <div class="chat-input-row">
      <input class="input" id="chat-input" maxlength="300"
             placeholder="Напиши вопрос (1–300 символов)" aria-label="Сообщение наставнику" />
      <button class="btn" id="chat-send" disabled aria-label="Отправить сообщение">Отправить</button>
    </div>
    <div class="chat-input-row" style="border-top:1px solid #eee">
      <button class="btn btn-ghost" id="chat-back">Вернуться к задаче</button>
      <span id="chat-left" class="attempts" aria-live="polite"></span>
    </div>
  `;
  document.body.appendChild(win);

  const messagesEl = win.querySelector("#chat-messages");
  const input = win.querySelector("#chat-input");
  const sendBtn = win.querySelector("#chat-send");
  const leftEl = win.querySelector("#chat-left");
  const quickEl = win.querySelector("#chat-quick");

  /**
   * Отрисовка сообщения.
   * @param {{role:string, content:string, is_auto?:boolean}} m
   */
  function appendMessage(m) {
    const div = document.createElement("div");
    div.className = `chat-msg ${m.role}${m.is_auto ? " auto" : ""}`;
    div.textContent = m.content;
    messagesEl.appendChild(div);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  try {
    const history = await getChatHistory(ctx.pointOrder);
    history.forEach(appendMessage);
  } catch {
    appendMessage({ role: "assistant", content: "История диалога пуста." });
  }

  function refreshSendState() {
    const v = input.value.trim();
    sendBtn.disabled = v.length === 0;
  }
  input.addEventListener("input", refreshSendState);
  refreshSendState();

  input.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !sendBtn.disabled) sendBtn.click();
  });

  async function doSend(text) {
    const message = (text ?? input.value).trim();
    if (!message) return;
    appendMessage({ role: "user", content: message });
    input.value = "";
    refreshSendState();
    try {
      const res = await sendChat(ctx.pointOrder, message);
      // Отрисовываем только последний ответ (история уже подтянута)
      appendMessage({ role: "assistant", content: res.reply, is_auto: res.auto });
      leftEl.textContent = `Осталось сообщений: ${res.messages_left}`;
      if (res.messages_left === 0) {
        appendMessage({
          role: "assistant",
          content: "Давай попробуем ещё раз с новыми силами",
        });
        input.disabled = true;
        sendBtn.disabled = true;
      }
    } catch (e) {
      appendMessage({
        role: "assistant",
        content:
          e.status === 422
            ? "Сообщение не отправлено: проверьте текст (1–300 символов)."
            : "Не удалось отправить сообщение. Проверьте подключение",
      });
    }
  }

  sendBtn.addEventListener("click", () => doSend());

  QUICK.forEach((text) => {
    const b = document.createElement("button");
    b.className = "btn btn-ghost";
    b.style.fontSize = ".85rem";
    b.textContent = text;
    b.addEventListener("click", () => doSend(text));
    quickEl.appendChild(b);
  });

  win.querySelector("#chat-close").addEventListener("click", () => win.remove());
  win.querySelector("#chat-back").addEventListener("click", () => win.remove());
  input.focus();
}