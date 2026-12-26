/* NEXUS V5.9 — cache versionné, données réseau prioritaires et mode hors ligne. */
const CACHE_NAME = 'nexus-v8-19';
const APP_BASE = new URL('./', self.location.href);
const CORE_FILES = [
  new URL('./', APP_BASE).href,
  new URL('index.html', APP_BASE).href,
  new URL('manifest.json', APP_BASE).href,
  new URL('styles.css', APP_BASE).href,
  new URL('app.js', APP_BASE).href,
  new URL('decouverte.js', APP_BASE).href,
  new URL('InstrumentSans.woff2', APP_BASE).href
];
const DATA_FILES = ['news.json', 'events.json', 'event_history.json'];
const DATA_KEYS = DATA_FILES.map(file => new URL(file, APP_BASE).href);
const MAX_RUNTIME_ENTRIES = 80;
// Nom hors du préfixe « nexus- » : conservé lors des mises à jour de l'application.
const EDITION_CACHE = 'edition-nexus';
const MAX_EDITION_IMAGES = 5;

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await Promise.all(CORE_FILES.map(async url => {
      try {
        const response = await fetch(url, { cache: 'reload' });
        if (response.ok) await cache.put(url, response);
      } catch (_) { /* L'installation peut continuer sans réseau. */ }
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(key => key.startsWith('nexus-') && key !== CACHE_NAME).map(key => caches.delete(key)));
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
    if (cached) {
      const headers = new Headers(cached.headers);
      headers.set('X-Nexus-Cache', '1');
      return new Response(cached.body, { status: cached.status, statusText: cached.statusText, headers });
    }
    return new Response('Contenu indisponible hors ligne.', {
      status: 503,
      headers: { 'Content-Type': 'text/plain; charset=utf-8' }
    });
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(CACHE_NAME);
  const cached = await cache.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response.ok && response.type !== 'opaque') {
    await cache.put(request, response.clone());
    await trimCache(cache);
  }
  return response;
}

async function trimCache(cache) {
  const keys = await cache.keys();
  const protectedKeys = new Set([...CORE_FILES, ...DATA_KEYS]);
  const runtime = keys.filter(request => !protectedKeys.has(new URL(request.url).href));
  if (runtime.length > MAX_RUNTIME_ENTRIES) {
    await Promise.all(runtime.slice(0, runtime.length - MAX_RUNTIME_ENTRIES).map(request => cache.delete(request)));
  }
}

/* Garde l'édition du jour : données, puis photos de la une (les précédentes sont retirées). */
async function keepEdition(images) {
  const cache = await caches.open(CACHE_NAME);
  const data = await Promise.all(DATA_KEYS.slice(0, 2).map(async url => {
    try {
      const response = await fetch(url, { cache: 'no-store' });
      if (response.ok) await cache.put(url, response);
    } catch (_) { /* Hors ligne : la copie existante reste valable. */ }
    return Boolean(await cache.match(url));
  }));
  const edition = await caches.open(EDITION_CACHE);
  const wanted = images.filter(url => /^https?:/.test(url)).slice(0, MAX_EDITION_IMAGES).map(url => new URL(url).href);
  for (const url of wanted) {
    if (await edition.match(url)) continue;
    try { await edition.put(url, await fetch(url, { mode: 'no-cors' })); } catch (_) { /* La photo manquera, pas le texte. */ }
  }
  for (const request of await edition.keys()) if (!wanted.includes(request.url)) await edition.delete(request);
  return { data: data.every(Boolean) };
}

self.addEventListener('message', event => {
  if (event.data?.type !== 'keep-edition' || !Array.isArray(event.data.images)) return;
  event.waitUntil(keepEdition(event.data.images).then(result => event.ports[0]?.postMessage(result)));
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) {
    if (request.destination === 'image') {
      event.respondWith(caches.open(EDITION_CACHE).then(cache => cache.match(url.href)).then(kept => kept || fetch(request)));
    }
    return;
  }
  const canonical = url.href.split('?')[0];
  if (DATA_KEYS.includes(canonical)) {
    event.respondWith(networkFirst(request, new Request(canonical)));
    return;
  }
  if (request.mode === 'navigate' || url.pathname.endsWith('.html') || url.pathname.endsWith('.js') || url.pathname.endsWith('.css') || url.pathname.endsWith('/manifest.json')) {
    event.respondWith(networkFirst(request));
    return;
  }
  event.respondWith(cacheFirst(request));
});

self.addEventListener('push', event => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; } catch (_) { /* Notification vide ou texte. */ }
  const title = data.title || 'NEXUS';
  const options = {
    body: data.body || 'Une nouvelle information est disponible.',
    icon: './icon-192.png',
    badge: './badge-96.png',
    data: { url: data.url || './' }
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil((async () => {
    const target = new URL(event.notification.data?.url || './', self.location.href);
    if (target.origin !== self.location.origin) return;
    const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const client of windows) {
      if ('focus' in client) {
        await client.focus();
        if ('navigate' in client) await client.navigate(target.href);
        return;
      }
    }
    await self.clients.openWindow(target.href);
  })());
});

// Alerte facultative, sans serveur : Android réveille l'application quand il le décide.
self.addEventListener('periodicsync', event => {
  if (event.tag === 'nexus-morning') event.waitUntil(Promise.allSettled([announceNews(), announceFollowed()]));
});

// Dossiers suivis : une alerte seulement si un lien jamais vu apparaît.
async function announceFollowed() {
  const hour = new Date().getHours();
  if (hour < 6) return;
  const meta = await caches.open('meta-nexus');
  const key = new URL('followed', APP_BASE).href;
  const known = await (await meta.match(key))?.json() || {};
  if (!Object.keys(known).length) return;
  const response = await fetch(new URL('event_history.json', APP_BASE), { cache: 'no-store' });
  if (!response.ok) return;
  const records = (await response.json()).events || [];
  for (const [id, links] of Object.entries(known)) {
    const record = records.find(item => item.stable_id === id);
    if (!record) continue;
    const current = (record.articles || []).map(item => item.link);
    const added = links ? current.filter(link => !links.includes(link)).length : 0;
    if (added) {
      await self.registration.showNotification('Dossier suivi', {
        body: `${added} nouvel${added > 1 ? 's' : ''} article${added > 1 ? 's' : ''} · ${record.title}`,
        icon: './icon-192.png', badge: './badge-96.png', tag: `nexus-follow-${id}`, data: { url: `./?dossier=${encodeURIComponent(id)}` }
      });
    }
    known[id] = [...new Set([...(links || []), ...current])].slice(-200);
  }
  await meta.put(key, new Response(JSON.stringify(known)));
}

async function announceNews() {
  const now = new Date();
  if (now.getHours() < 6) return;
  // Nom hors du préfixe « nexus- » : le nettoyage des anciens caches ne l'efface pas.
  const meta = await caches.open('meta-nexus');
  const key = new URL('last-alert', APP_BASE).href;
  const previous = await (await meta.match(key))?.json() || {};
  const today = now.toDateString();
  if (previous.day === today) return;
  const response = await fetch(new URL('news.json', APP_BASE), { cache: 'no-store' });
  if (!response.ok) return;
  const news = await response.json();
  const articles = Array.isArray(news.articles) ? news.articles : [];
  if (!articles.length || previous.updated === news.updated_at) return;
  await self.registration.showNotification('NEXUS', {
    body: `À la une : ${articles[0].title}`, icon: './icon-192.png', badge: './badge-96.png', tag: 'nexus-morning', data: { url: './' }
  });
  await meta.put(key, new Response(JSON.stringify({ day: today, updated: news.updated_at })));
}
