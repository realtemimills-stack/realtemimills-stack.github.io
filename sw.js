// Olificec service worker: serves Temi Mills' own songs (saved by the fan on community.html) from the device cache.
// It only ever touches /music/ files hosted on this site. Nothing else is cached or downloaded.
const SONGS = "olificec-songs-v1";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin || !url.pathname.startsWith("/music/")) return;
  event.respondWith((async () => {
    const cache = await caches.open(SONGS);
    const hit = await cache.match(url.pathname);
    if (!hit) return fetch(event.request);
    const range = event.request.headers.get("range");
    if (!range) return hit;
    // Audio players ask for byte ranges; slice the cached file.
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
