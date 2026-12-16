/**
 * Управление звуком приложения: озвучка, аудио, SpeechSynthesis.
 * @module sound
 */

const SOUND_KEY = "mw_sound_enabled";
const listeners = new Set();

/** Включён ли звук. */
export function isSoundEnabled() {
  return localStorage.getItem(SOUND_KEY) === "1";
}

/**
 * Включает/выключает звук.
 * @param {boolean} on
 */
export function setSoundEnabled(on) {
  localStorage.setItem(SOUND_KEY, on ? "1" : "0");
  if (!on) {
    // Останавливаем всё, что играет
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    document.querySelectorAll("audio").forEach((a) => a.pause());
  }
  listeners.forEach((fn) => fn(on));
}

/** Подписка на изменение звука (для кнопки в шапке). */
export function onSoundChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/**
 * Безопасно проигрывает аудио, если звук включён.
 * @param {HTMLAudioElement} audioEl
 * @returns {Promise<boolean>}
 */
export async function playAudio(audioEl) {
  if (!isSoundEnabled()) return false;
  try {
    await audioEl.play();
    return true;
  } catch {
    return false;
  }
}

/**
 * Озвучивает текст, если звук включён.
 * @param {string} text
 * @param {string} [lang]
 * @returns {boolean} true, если запустили
 */
export function speak(text, lang = "ru-RU") {
  if (!isSoundEnabled() || !text) return false;
  if (!("speechSynthesis" in window)) return false;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = lang;
  utter.rate = 0.95;
  window.speechSynthesis.speak(utter);
  return true;
}

/** Останавливает озвучку. */
export function stopSpeech() {
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
}