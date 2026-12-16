/**
 * Плеер панорамы Яндекс.Карт (API v2.1).
 * @module panorama
 */

let ymapsLoaded = null;

/**
 * Динамически подгружает API Яндекс.Карт v2.1.
 * @param {string} apiKey
 * @returns {Promise<boolean>}
 */
export function loadYmaps(apiKey) {
  if (ymapsLoaded) return ymapsLoaded;
  ymapsLoaded = new Promise((resolve) => {
    if (!apiKey) {
      resolve(false);
      return;
    }
    const script = document.createElement("script");
    script.src = `https://api-maps.yandex.ru/2.1/?apikey=${encodeURIComponent(apiKey)}&lang=ru_RU&load=package.full,panorama.isSupported,panorama.locate,panorama.Player`;
    script.async = true;
    script.onload = () => {
      window.ymaps.ready(() => resolve(true));
    };
    script.onerror = () => resolve(false);
    document.head.appendChild(script);
    // Таймаут на случай медленной сети
    setTimeout(() => resolve(!!window.ymaps), 8000);
  });
  return ymapsLoaded;
}

/**
 * Инициализирует панораму в контейнере.
 * @param {HTMLElement} container
 * @param {{lat:number,lon:number,heading:number,pitch:number}} coords
 * @param {(err: Error)=>void} [onError]
 * @returns {Promise<{reset:()=>void}|null>}
 */
export async function initPanorama(container, coords, onError) {
  const ready = await loadYmaps(window.__YANDEX_MAPS_KEY__ || "");
  if (!ready || !window.ymaps) {
    onError?.(new Error("Панорама недоступна"));
    return null;
  }
  try {
    // Ищем панораму по координатам
    const panoramas = await window.ymaps.panorama.locate([coords.lat, coords.lon]);
    if (!panoramas || panoramas.length === 0) {
      onError?.(new Error("Точная панорама не найдена"));
      return null;
    }
    const pano = panoramas[0];
    const player = new window.ymaps.panorama.Player(container, pano, {
      direction: [coords.heading, coords.pitch],
    });
    return {
      reset: () => {
        // Сброс направления
        player.setDirection([coords.heading, coords.pitch]);
      },
    };
  } catch (e) {
    onError?.(e);
    return null;
  }
}