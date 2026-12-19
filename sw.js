/* NEXUS V5.5 — cache de la mémoire documentaire sous /NEXUS/ */
const CACHE_NAME = "nexus-v7";
const CORE_FILES = ["./", "./index.html", "./manifest.json", "./icon-192.png", "./icon-512.png"];
const APP_BASE = new URL("./", self.location.href);
const NEWS_KEY = new URL("news.json", APP_BASE).href;
const EVENTS_KEY = new URL("events.json", APP_BASE).href;
const EVENT_HISTORY_KEY = new URL("event_history.json", APP_BASE).href;
const MAX_RUNTIME_ENTRIES = 80;

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await Promise.all(CORE_FILES.map(async file => {
      try {
        const url = new URL(file, APP_BASE).href;
        const response = await fetch(url, { cache: "reload" });
        if (response.ok) await cache.put(url, response);
      } catch (_) {}
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(key => key.startsWith("nexus-") && key !== CACHE_NAME)
      .map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

async function networkFirst(request, cacheKey = request) {
  const cache = await caches.open(CACHE_NAME);
  try {
    const response = await fetch(request);
    if (response.ok) await cache.put(cacheKey, response.clone());
    return response;
  } catch (_) {
    const cached = await cache.match(cacheKey);
    if (cached) return cached;
    return new Response("Contenu indisponible hors ligne.", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8" }
    });
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(CACHE_NAME);
  const cached = await cache.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response.ok && response.type !== "opaque") {
    await cache.put(request, response.clone());
    await trimCache(cache);
  }
  return response;
}

async function trimCache(cache) {
  const keys = await cache.keys();
  const runtime = keys.filter(request => {
    const url = new URL(request.url);
    return url.href !== NEWS_KEY && url.href !== EVENTS_KEY && url.href !== EVENT_HISTORY_KEY &&
      !CORE_FILES.some(file => new URL(file, APP_BASE).href === url.href);
  });
  if (runtime.length > MAX_RUNTIME_ENTRIES) {
    await Promise.all(runtime.slice(0, runtime.length - MAX_RUNTIME_ENTRIES)
      .map(request => cache.delete(request)));
  }
}

self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (url.href.split("?")[0] === NEWS_KEY) {
    event.respondWith(networkFirst(request, new Request(NEWS_KEY)));
    return;
  }
  if (url.href.split("?")[0] === EVENTS_KEY) {
    event.respondWith(networkFirst(request, new Request(EVENTS_KEY)));
    return;
  }
  if (url.href.split("?")[0] === EVENT_HISTORY_KEY) {
    event.respondWith(networkFirst(request, new Request(EVENT_HISTORY_KEY)));
    return;
  }
  if (request.mode === "navigate" || url.pathname.endsWith(".html") ||
      url.pathname.endsWith("/manifest.json")) {
    event.respondWith(networkFirst(request));
    return;
  }
  event.respondWith(cacheFirst(request));
});

self.addEventListener("push", event => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; } catch (_) {}
  const title = data.title || "NEXUS";
  const options = {
    body: data.body || "Une nouvelle information est disponible.",
    icon: "./icon-192.png",
    badge: "./icon-192.png",
    data: { url: data.url || "./" }
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener("notificationclick", event => {
  event.notification.close();
  event.waitUntil((async () => {
    const target = new URL(event.notification.data?.url || "./", self.location.href);
    if (target.origin !== self.location.origin) return;
    const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const client of windows) {
      if ("focus" in client) {
        await client.focus();
        if ("navigate" in client) await client.navigate(target.href);
        return;
      }
    }
    await self.clients.openWindow(target.href);
  })());
});
