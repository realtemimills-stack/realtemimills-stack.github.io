/* Olificec service worker v6: NETWORK-FIRST. Pages and data always come from the network;
   the saved copy is used only when the phone is offline. Replaces and cleans up the old
   stale-while-revalidate worker (its caches are deleted on activate). */
const VERSION = "v6";
const SONGS = "olificec-songs-v1";
const PAGES = "olificec-pages-" + VERSION;
const PRECACHE = ["/icons/olificec-192.png"];
const keep = [SONGS, PAGES];

self.addEventListener("install", e => {
  self.skipWaiting();
  e.waitUntil(caches.open(PAGES).then(c => c.addAll(PRECACHE)).catch(() => {}));
});
self.addEventListener("activate", e => e.waitUntil((async () => {
  try {
    const names = await caches.keys();
    await Promise.all(names.filter(n => n.startsWith("olificec-") && !keep.includes(n)).map(n => caches.delete(n)));
  } catch (err) {}
  await self.clients.claim();
})()));

/* Emergency switch: visiting any page with ?nosw=1 removes this worker and its page cache. */
async function killSwitch() {
  try { await caches.delete(PAGES); } catch (e) {}
  try { await self.registration.unregister(); } catch (e) {}
}

function cachePath(p) {
  return p === "/" || /\.html$/.test(p) || p === "/js/news.js" || /^\/data\/[\w-]+\.json$/.test(p);
}

function networkFirst(event, key) {
  event.respondWith((async () => {
    try {
      const res = await fetch(event.request);
      if (res && res.ok && res.type === "basic") {
        const copy = res.clone();
        event.waitUntil(caches.open(PAGES).then(c => c.put(key, copy)).catch(() => {}));
      }
      return res;
    } catch (err) {
      const hit = await caches.match(key).catch(() => null);
      if (hit) return hit;
      if (key.endsWith(".json")) return new Response('{"items":[],"offline":true}', { status: 503, headers: { "Content-Type": "application/json" } });
      return new Response("<!doctype html><meta name=viewport content='width=device-width'><title>Offline</title><body style='font:16px system-ui,sans-serif;padding:24px'><h1>You are offline</h1><p>Olificec will load again when your data is back. <a href='/'>Try again</a></p>", { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } });
    }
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
