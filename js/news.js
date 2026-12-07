/* olf-compat: tiny shims so old Android browsers (Chrome 37+, UC, KaiOS) run this file */
(function(){if(window.NodeList&&!NodeList.prototype.forEach)NodeList.prototype.forEach=Array.prototype.forEach;
var E=window.Element&&Element.prototype;if(E&&!E.matches)E.matches=E.msMatchesSelector||E.webkitMatchesSelector;
if(E&&!E.closest)E.closest=function(s){var n=this;while(n&&n.nodeType===1){if(n.matches(s))return n;n=n.parentNode}return null};
if(E&&!E.remove)E.remove=function(){if(this.parentNode)this.parentNode.removeChild(this)};
if(!window.fetch&&window.Promise&&window.XMLHttpRequest)window.fetch=function(u){return new Promise(function(ok,no){var x=new XMLHttpRequest();x.open("GET",u,true);
x.onload=function(){var t=x.responseText;ok({ok:x.status>=200&&x.status<300,status:x.status,json:function(){return Promise.resolve(JSON.parse(t))},text:function(){return Promise.resolve(t)}})};
x.onerror=function(){no(new TypeError("network"))};x.send()})};})();
(function () {
  var NG = [], US = [], filter = "all", savedAt = "";
  var list = document.getElementById("list"), badge = document.getElementById("badge");
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function ago(ms) {
    if (!ms) return "";
    var m = Math.round((Date.now() - ms) / 60000);
    if (m < 1) return "just now";
    if (m < 60) return m + " min ago";
    if (m < 1440) return Math.round(m / 60) + " h ago";
    return new Date(ms).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  }
  function norm(items, c) {
    return (items || []).filter(function (p) { return p && p.t && /^https:\/\//.test(p.u || ""); })
      .map(function (p) { return { t: p.t, u: p.u, s: p.s, ts: (p.ts || 0) * 1000, c: c }; })
      .sort(function (a, b) { return b.ts - a.ts; });
  }
  function mixed() {
    var out = [], i = 0;
    for (; i < Math.max(NG.length, US.length); i++) { if (NG[i]) out.push(NG[i]); if (US[i]) out.push(US[i]); }
    return out;
  }
  function draw() {
    var items = filter === "ng" ? NG : filter === "us" ? US : mixed();
    if (!items.length) { list.innerHTML = '<p class="mut">No news saved yet. Connect to the internet once and it will be kept for offline reading.</p>'; return; }
    list.innerHTML = items.map(function (p) {
      return '<a class="it ' + p.c + '" href="' + esc(p.u) + '" target="_blank" rel="noopener nofollow"><h2>' + esc(p.t) + '</h2><small><span class="flag">' + (p.c === "ng" ? "🇳🇬" : "🇺🇸") + " " + esc(p.s) + "</span>" + esc(ago(p.ts)) + "</small></a>";
    }).join("");
  }
  function stamp() {
    var t = savedAt ? new Date(savedAt) : null, when = t && !isNaN(t) ? t.toLocaleString(undefined, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }) : "unknown";
    if (!navigator.onLine) { badge.textContent = "Offline · last updated " + when; badge.className = "badge off"; }
    else { badge.textContent = "Updated " + when; badge.className = "badge"; }
  }
  function get(u) { return fetch(u, { cache: "no-store" }).then(function (r) { return r.json(); }).catch(function () { return {}; }); }
  function load() {
    return Promise.all([get("/data/naija-news.json"), get("/data/us-news.json")]).then(function (r) {
      if (r[0].items && r[0].items.length) NG = norm(r[0].items, "ng");
      if (r[1].items && r[1].items.length) US = norm(r[1].items, "us");
      var g = [r[0].generated_at, r[1].generated_at].filter(Boolean).sort();
      if (g.length) savedAt = g[g.length - 1];
      draw(); stamp();
    });
  }
  document.querySelectorAll(".tab").forEach(function (b) {
    b.addEventListener("click", function () {
      document.querySelectorAll(".tab").forEach(function (x) { x.classList.remove("on"); });
      b.classList.add("on"); filter = b.getAttribute("data-f"); draw();
    });
  });
  window.addEventListener("online", function () { stamp(); load(); });
  window.addEventListener("offline", stamp);
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(function () {});
    navigator.serviceWorker.addEventListener("message", function (e) {
      if (e.data && e.data.type === "olf-updated" && /news\.json$/.test(e.data.path)) load();
    });
  }
  var deferred = null, btn = document.getElementById("install");
  window.addEventListener("beforeinstallprompt", function (e) { e.preventDefault(); deferred = e; btn.style.display = "inline-block"; });
  btn.addEventListener("click", function () {
    if (!deferred) return;
    deferred.prompt();
    deferred.userChoice.finally(function () { deferred = null; btn.style.display = "none"; });
  });
  window.addEventListener("appinstalled", function () { btn.style.display = "none"; });
  var standalone = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  if (/iphone|ipad|ipod/i.test(navigator.userAgent) && !standalone) document.getElementById("iosTip").style.display = "block";
  load();
})();
