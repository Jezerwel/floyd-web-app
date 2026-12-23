/* global caches, clearTimeout, clients, fetch, location, Response, self, setTimeout, URL */

const BUILD_VERSION = "dev";
const BUILD_ASSETS = [];
const CACHE_PREFIX = "hagis-shell-";
const LEGACY_CACHE_PREFIX = "floyd-feeder-shell-"; // caches from before the rename to HAGIS
const CACHE_NAME = CACHE_PREFIX + BUILD_VERSION;
const NAVIGATION_TIMEOUT_MS = 3_000;
const APP_SHELL = [
  "/",
  "/index.html",
  "/manifest.webmanifest",
  "/icon-192.svg",
  "/icon-512.svg",
  ...BUILD_ASSETS,
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(APP_SHELL))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys
          .filter((key) => (key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME) || key.startsWith(LEGACY_CACHE_PREFIX))
          .map((key) => caches.delete(key)),
      ))
      .then(() => clients.claim()),
  );
});

// Weak signal at the pond can leave a request hanging, so do not wait long for the network.
async function navigationResponse(request) {
  const network = fetch(request);
  let timer;
  const timeout = new Promise((resolve) => { timer = setTimeout(resolve, NAVIGATION_TIMEOUT_MS); });
  const response = await Promise.race([network.catch(() => undefined), timeout]);
  clearTimeout(timer);
  // A redirect arrives as an opaque response with ok === false; the browser must follow it.
  if (response && (response.ok || response.type === "opaqueredirect")) return response;
  const cached = await caches.open(CACHE_NAME)
    .then((cache) => cache.match("/index.html"))
    .catch(() => undefined);
  return cached ?? response ?? network.catch(() => Response.error());
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const requestUrl = new URL(request.url);

  if (request.method !== "GET" || requestUrl.origin !== location.origin) return;

  if (request.mode === "navigate") {
    event.respondWith(navigationResponse(request));
    return;
  }

  if (!APP_SHELL.includes(requestUrl.pathname)) return;

  event.respondWith(
    caches.open(CACHE_NAME)
      // Use the precache key so module requests still match responses that vary by Origin.
      .then((cache) => cache.match(requestUrl.pathname))
      .then((cached) => cached ?? fetch(request)),
  );
});
