/**
 * Плеер панорамы Яндекс.Карт (API ymaps3 / panorama.locate).
 * Работает без ключа? Нет — в этом случае сразу fallback в текстовый режим.
 * @module panorama
 */

let ymapsLoaded = null;

/**
 * Динамически подгружает API Яндекс.Карт.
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
    script.src = `https://api-maps.yandex.ru/v3/?apikey=${encodeURIComponent(apiKey)}&lang=ru_RU`;
    script.async = true;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.head.appendChild(script);
    // Таймаут на случай медленной сети
    setTimeout(() => resolve(!!window.ymaps3), 8000);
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
  if (!ready || !window.ymaps3) {
    onError?.(new Error("Панорама недоступна"));
    return null;
  }
  try {
    await window.ymaps3.ready;
    const { panorama } = window.ymaps3;
    const layer = await panorama.locate({
      center: [coords.lat, coords.lon],
      span: [0.03, 0.03],
    });
    if (!layer || layer.length === 0) {
      onError?.(new Error("Точная панорама не найдена"));
      return null;
    }
    const pano = layer[0];
    const viewer = new panorama.Panorama(container, {
      position: { ...pano.position, ...(coords.heading ? { heading: coords.heading } : {}) },
      layer: pano.layer,
      controls: ["panoramaRotate", "panoramaZoom"],
      direction: coords.heading ?? 0,
    });
    return {
      reset() {
        try {
          viewer.setPosition({
            ...viewer.getPosition(),
            direction: coords.heading ?? 0,
          });
        } catch {
          /* noop */
        }
      },
    };
  } catch (e) {
    console.warn("Ошибка панорамы:", e);
    onError?.(e instanceof Error ? e : new Error(String(e)));
    return null;
  }
}