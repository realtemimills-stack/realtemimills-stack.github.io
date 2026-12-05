const SONGS = "olificec-songs-v1";
const PAGES = "olificec-pages-v2";
const PRECACHE = ["/news.html", "/js/news.js", "/news-manifest.json", "/icons/olificec-192.png", "/icons/olificec-512.png"];
const keep = [SONGS, PAGES];

self.addEventListener("install", e => {
  self.skipWaiting();
  e.waitUntil(caches.open(PAGES).then(c => c.addAll(PRECACHE)).catch(() => {}));
});
self.addEventListener("activate", e => e.waitUntil((async () => {
  const names = await caches.keys();
  await Promise.all(names.filter(n => n.startsWith("olificec-") && !keep.includes(n)).map(n => caches.delete(n)));
  await self.clients.claim();
})()));

function swrPath(p) {
  return p === "/" || p === "/index.html" || p === "/news.html" || p === "/js/news.js" || /^\/data\/[\w-]+\.json$/.test(p);
}

async function notify(path) {
  const all = await self.clients.matchAll({ type: "window" });
  all.forEach(c => c.postMessage({ type: "olf-updated", path }));
}

function staleWhileRevalidate(event, path) {
  const key = path === "/index.html" ? "/" : path;
  event.respondWith((async () => {
    const cache = await caches.open(PAGES);
    const cached = await cache.match(key);
    const network = fetch(event.request, { cache: "no-store" }).then(async res => {
      if (res && res.ok) {
        const old = cached ? await cached.clone().text() : null;
        const copy = res.clone();
        const body = await copy.text();
        await cache.put(key, new Response(body, { headers: { "Content-Type": res.headers.get("Content-Type") || "text/html", "X-Saved-At": new Date().toISOString() } }));
        if (cached && old !== body) notify(key);
      }
      return res;
    }).catch(() => null);
    if (cached) { event.waitUntil(network); return cached; }
    const res = await network;
    return res || new Response(key.endsWith(".json") ? '{"items":[],"offline":true}' : "Offline", { status: 503, headers: { "Content-Type": key.endsWith(".json") ? "application/json" : "text/plain" } });
  })());
}

self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin) return;
  if (swrPath(url.pathname)) return staleWhileRevalidate(event, url.pathname);
  if (!url.pathname.startsWith("/music/")) return;
  event.respondWith((async () => {
    const cache = await caches.open(SONGS);
    const hit = await cache.match(url.pathname);
    if (!hit) return fetch(event.request);
    const range = event.request.headers.get("range");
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
  })());
});
