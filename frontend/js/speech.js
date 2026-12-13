/**
 * Web Speech API: озвучивание рассказа о точке.
 * Graceful degradation — если API нет, кнопка скрыта.
 * @module speech
 */

let currentUtterance = null;

/**
 * Проверяет поддержку синтеза речи.
 * @returns {boolean}
 */
export function isSpeechSupported() {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

/**
 * Останавливает текущую озвучку.
 */
export function stopSpeech() {
  if (isSpeechSupported()) {
    window.speechSynthesis.cancel();
    currentUtterance = null;
  }
}

/**
 * Озвучивает текст (повторный вызов перезапускает с начала).
 * @param {string} text
 * @param {string} [lang]
 */
export function speak(text, lang = "ru-RU") {
  if (!isSpeechSupported() || !text) return;
  stopSpeech();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = lang;
  utter.rate = 0.95;
  utter.pitch = 1;
  currentUtterance = utter;
  window.speechSynthesis.speak(utter);
}

/**
 * Создаёт кнопку «Прослушать», скрытую при отсутствии поддержки.
 * @param {string} text
 * @returns {HTMLButtonElement}
 */
export function createSpeakButton(text) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "btn btn-ghost";
  btn.textContent = "🔈 Прослушать";
  btn.setAttribute("aria-label", "Прослушать рассказ о точке");
  if (!isSpeechSupported()) {
    btn.hidden = true;
    return btn;
  }
  btn.addEventListener("click", () => speak(text));
  return btn;
}