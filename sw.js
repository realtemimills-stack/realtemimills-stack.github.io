/* Olificec service worker v4: network-first with a short timeout, cache only as a fallback.
   Never leaves a page blank: any error falls straight through to the normal network. */
const VERSION = "v4";
const SONGS = "olificec-songs-v1";
const PAGES = "olificec-pages-" + VERSION;
const PRECACHE = ["/news.html", "/js/news.js", "/news-manifest.json", "/icons/olificec-192.png"];
const keep = [SONGS, PAGES];
const TIMEOUT = 3000;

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
    let cache = null;
    try { cache = await caches.open(PAGES); } catch (e) {}
    const net = fetch(event.request).then(res => {
      if (res && res.ok && res.type === "basic" && cache) {
        const copy = res.clone();
        event.waitUntil(cache.put(key, copy).catch(() => {}));
      }
      return res;
    });
    const timer = new Promise(r => setTimeout(r, TIMEOUT, "timeout"));
    try {
      const first = await Promise.race([net, timer]);
      if (first !== "timeout") return first;
      const hit = cache && await cache.match(key);
      if (hit) { event.waitUntil(net.catch(() => {})); return hit; }
      return await net;
    } catch (err) {
      const hit = cache && await cache.match(key).catch(() => null);
      if (hit) return hit;
      if (key.endsWith(".json")) return new Response('{"items":[],"offline":true}', { status: 503, headers: { "Content-Type": "application/json" } });
      return fetch(event.request);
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
