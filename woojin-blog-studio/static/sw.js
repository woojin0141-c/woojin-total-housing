// Woojin Control Center v5.0 — Zero-Token Mobile PWA Service Worker
// Caches shell assets only; API requests always hit live local/Tailscale server.

const CACHE_NAME = "woojin-control-v515";
const SHELL_ASSETS = [
  "/",
  "/static/manifest.json",
  "/static/style.css?v=5.0.0",
  "/static/v5_simple_mode.js?v=5.1.5",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS).catch(() => {}))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.pathname.startsWith("/api/") || event.request.method !== "GET") {
    return; // Never cache API calls or mutations
  }
  event.respondWith(
    fetch(event.request).catch(() => caches.match(event.request))
  );
});
