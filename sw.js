/* Olificec service worker v7 (installable app). NETWORK-FIRST for pages and data: the saved copy is used only
   when offline. Precaches the app shell (home, search, movies, app page, offline page, styles, scripts, icons,
   search index) and keeps the most recently viewed pages (up to MAX_PAGES). Only same-origin requests are ever
   cached: audio and video from other sites (YouTube, archive.org, Commons, Audiomack...) always go straight to
   the network. The /music/ cache holds only Olificec's own songs a fan chose to save. */
const VERSION = "v7";
const SONGS = "olificec-songs-v1";
const PAGES = "olificec-pages-" + VERSION;
const SHELL = "olificec-shell-" + VERSION;
const MAX_PAGES = 80;
const PRECACHE = ["/", "/offline.html", "/search.html", "/movies.html", "/app.html", "/charts.html", "/data/search-index.json",
  "/olf.css?v=9", "/mp.css?v=9", "/olf-bar.css?v=2", "/js/olf-bar.js?v=2", "/js/olf-extra.js?v=1", "/js/olf-search.js?v=2", "/js/compat.js?v=1",
  "/js/sw-reg.js?v=9", "/js/movies.js?v=1", "/js/movie.js?v=1", "/manifest.webmanifest",
  "/icons/olificec-192.png", "/icons/olificec-512.png", "/icons/olificec-maskable-512.png"];
const keep = [SONGS, PAGES, SHELL];

self.addEventListener("install", e => {
  self.skipWaiting();
  e.waitUntil(caches.open(SHELL).then(c => Promise.all(PRECACHE.map(u => c.add(new Request(u, { cache: "reload" })).catch(() => null)))).catch(() => {}));
});
self.addEventListener("activate", e => e.waitUntil((async () => {
  try {
    const names = await caches.keys();
    await Promise.all(names.filter(n => n.startsWith("olificec-") && !keep.includes(n)).map(n => caches.delete(n)));
  } catch (err) {}
  await self.clients.claim();
})()));

/* Emergency switch: visiting any page with ?nosw=1 removes this worker and its caches. */
async function killSwitch() {
  try { await caches.delete(PAGES); await caches.delete(SHELL); } catch (e) {}
  try { await self.registration.unregister(); } catch (e) {}
}

function cachePath(p) {
  return p === "/" || /\.html$/.test(p) || p === "/js/news.js" || /^\/data\/[\w-]+\.json$/.test(p);
}
function staticPath(p) {
  return /\.(css|js|png|jpg|jpeg|webp|svg|ico|woff2?|webmanifest)$/.test(p) && !p.startsWith("/music/") && !p.startsWith("/media/");
}

async function trim() {
  try {
    const c = await caches.open(PAGES); const k = await c.keys();
    for (let i = 0; i < k.length - MAX_PAGES; i++) await c.delete(k[i]);
  } catch (e) {}
}

function networkFirst(event, key) {
  event.respondWith((async () => {
    try {
      const res = await fetch(event.request);
      if (res && res.ok && res.type === "basic") {
        const copy = res.clone();
        event.waitUntil(caches.open(PAGES).then(c => c.delete(key).then(() => c.put(key, copy))).then(trim).catch(() => {}));
      }
      return res;
    } catch (err) {
      const hit = (await caches.match(key).catch(() => null)) || (await caches.match(key, { ignoreSearch: true }).catch(() => null));
      if (hit) return hit;
      if (key.endsWith(".json")) return new Response('{"items":[],"offline":true}', { status: 503, headers: { "Content-Type": "application/json" } });
      const off = await caches.match("/offline.html").catch(() => null);
      if (off) return off;
      return new Response("<!doctype html><meta name=viewport content='width=device-width'><title>Offline</title><body style='font:16px system-ui,sans-serif;padding:24px'><h1>You are offline</h1><p>Olificec will load again when your data is back. <a href='/'>Try again</a></p>", { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } });
    }
  })());
}

function staleWhileRevalidate(event) {
  event.respondWith((async () => {
    const cache = await caches.open(SHELL);
    const hit = await cache.match(event.request).catch(() => null);
    const net = fetch(event.request).then(res => {
      if (res && res.ok && res.type === "basic") cache.put(event.request, res.clone()).catch(() => {});
      return res;
    }).catch(() => hit || Response.error());
    return hit || net;
  })());
}

self.addEventListener("fetch", event => {
  const req = event.request;
  let url;
  try { url = new URL(req.url); } catch (e) { return; }
  if (req.method !== "GET" || url.origin !== location.origin) return;
  if (url.searchParams.get("nosw") === "1") { event.waitUntil(killSwitch()); return; }
  /* Private and signed-in pages always go straight to the network, never cached. */
  if (/^\/(admin|chat|profile|friends|privacy-community)\.html$/.test(url.pathname) || /^\/js\/admin\.js$/.test(url.pathname) || url.pathname === "/data/earnings.json" || url.pathname === "/data/status.json") return;
  if (req.mode === "navigate" || cachePath(url.pathname)) {
    const key = url.pathname === "/index.html" ? "/" : url.pathname;
    return networkFirst(event, key);
  }
  if (staticPath(url.pathname)) return staleWhileRevalidate(event);
  if (!url.pathname.startsWith("/music/")) return;
  event.respondWith((async () => {
    try {
      const cache = await caches.open(SONGS);
      const hit = await cache.match(url.pathname);
      if (!hit) return fetch(req);
      const range = req.headers.get("range");
      if (!range) return hit;
      const buf = await hit.arrayBuffer();
      const m = /bytes=(\d*)-(\d*)/.exec(range) || [];
      let start = m[1] ? parseInt(m[1], 10) : 0;
      let end = m[2] ? parseInt(m[2], 10) : buf.byteLength - 1;
      if (!m[1] && m[2]) { start = buf.byteLength - parseInt(m[2], 10); end = buf.byteLength - 1; }
      end = Math.min(end, buf.byteLength - 1);
      return new Response(buf.slice(start, end + 1), { status: 206, statusText: "Partial Content", headers: {
        "Content-Type": hit.headers.get("Content-Type") || "audio/mpeg",
        "Content-Range": `bytes ${start}-${end}/${buf.byteLength}`,
        "Content-Length": String(end - start + 1), "Accept-Ranges": "bytes" } });
    } catch (e) { return fetch(req); }
  })());
});
