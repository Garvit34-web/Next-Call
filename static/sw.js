const CACHE_NAME = "next-call-static-v1";
const STATIC_ASSETS = [
  "/static/manifest.json",
  "/static/logo.png",
  "/static/favicon.png",
  "/static/icon-192.png",
  "/static/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // Never cache page POST/HTML replies or API routes (/transcribe, /speak).
  if (!url.pathname.startsWith("/static/")) return;

  event.respondWith(
    caches.match(req).then((cached) => cached || fetch(req))
  );
});
