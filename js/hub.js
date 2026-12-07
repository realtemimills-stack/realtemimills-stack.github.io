/* olf-compat: tiny shims so old Android browsers (Chrome 37+, UC, KaiOS) run this file */
(function(){if(window.NodeList&&!NodeList.prototype.forEach)NodeList.prototype.forEach=Array.prototype.forEach;
var E=window.Element&&Element.prototype;if(E&&!E.matches)E.matches=E.msMatchesSelector||E.webkitMatchesSelector;
if(E&&!E.closest)E.closest=function(s){var n=this;while(n&&n.nodeType===1){if(n.matches(s))return n;n=n.parentNode}return null};
if(E&&!E.remove)E.remove=function(){if(this.parentNode)this.parentNode.removeChild(this)};
if(!window.fetch&&window.Promise&&window.XMLHttpRequest)window.fetch=function(u){return new Promise(function(ok,no){var x=new XMLHttpRequest();x.open("GET",u,true);
x.onload=function(){var t=x.responseText;ok({ok:x.status>=200&&x.status<300,status:x.status,json:function(){return Promise.resolve(JSON.parse(t))},text:function(){return Promise.resolve(t)}})};
x.onerror=function(){no(new TypeError("network"))};x.send()})};})();
/* Olificec Music Hub: chart, news and videos from same-origin JSON; song submissions by email. */
(function () {
function $(i) { return document.getElementById(i); }
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
function ok(u) { u = String(u || "").trim(); return /^(https:|\/|#)/i.test(u) ? u : ""; }
function get(u) { return fetch(u, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw 0; return r.json(); }); }
function ago(ms) { if (!ms) return ""; var m = Math.round((Date.now() - ms) / 60000); if (m < 60) return Math.max(m, 1) + " min ago"; if (m < 1440) return Math.round(m / 60) + " h ago"; return new Date(ms).toLocaleDateString(undefined, { day: "numeric", month: "short" }); }

get("/data/charts.json").then(function (d) {
  var E = (d.entries || []).filter(function (x) { return x && x.title && x.show !== false; }).sort(function (a, b) { return (a.position || 99) - (b.position || 99); }).slice(0, 10);
  if (d.heading) $("hotH").textContent = d.heading;
  if (d.note) $("hotNote").textContent = d.note;
  if (!E.length) return;
  $("hotList").innerHTML = E.map(function (x, i) {
    var u = ok(x.link), t = "<b>" + esc(x.title) + "</b><br><small class=\"mut\">" + esc(x.artist || "") + "</small>";
    return '<li><span class="n">' + (i + 1) + "</span>" + (ok(x.cover) ? '<img src="' + esc(x.cover) + '" alt="' + esc(x.title) + ' cover" width="48" height="48" loading="lazy">' : "") + "<div>" + (u ? '<a href="' + esc(u) + '"' + (/^https:/.test(u) ? ' target="_blank" rel="noopener"' : "") + ">" + t + "</a>" : t) + "</div></li>";
  }).join("");
}).catch(function () {});

var NEWS = { ng: [], us: [] };
function drawNews(k) {
  var L = NEWS[k] || [];
  $("newsList").innerHTML = L.length ? L.slice(0, 6).map(function (p) {
    return '<div class="row">' + (p.i && /^https:/.test(p.i) ? '<img src="' + esc(p.i) + '" alt="' + esc(p.t) + '" width="64" height="64" loading="lazy" referrerpolicy="no-referrer">' : "") + '<div class="tx"><a href="' + esc(p.u) + '" target="_blank" rel="noopener nofollow"><h3>' + esc(p.t) + '</h3></a><small><span class="src">' + esc(p.s) + "</span>" + esc(ago((p.ts || 0) * 1000)) + "</small></div></div>";
  }).join("") : '<p class="mut">No headlines right now.</p>';
  $("newsList").querySelectorAll("img").forEach(function (im) { im.addEventListener("error", function () { im.remove(); }); });
}
Promise.all([get("/data/naija-news.json").catch(function () { return {}; }), get("/data/us-news.json").catch(function () { return {}; })]).then(function (r) {
  NEWS.ng = (r[0].items || []).filter(function (p) { return /^https:\/\//.test(p.u || ""); });
  NEWS.us = (r[1].items || []).filter(function (p) { return /^https:\/\//.test(p.u || ""); });
  drawNews("ng");
});
document.querySelectorAll(".tabs2 button").forEach(function (b) {
  b.addEventListener("click", function () { document.querySelectorAll(".tabs2 button").forEach(function (x) { x.classList.remove("on"); }); b.classList.add("on"); drawNews(b.getAttribute("data-n")); });
});

get("/data/youtube.json").then(function (j) {
  var V = (j.videos || []).slice(0, 6); if (!V.length) throw 0;
  $("vidList").innerHTML = V.map(function (v) {
    var u = /^https:\/\/(www\.)?youtube\.com\//.test(v.url) ? v.url : "https://www.youtube.com/watch?v=" + encodeURIComponent(v.id);
    return '<div class="row"><img src="https://i.ytimg.com/vi/' + encodeURIComponent(v.id) + '/mqdefault.jpg" alt="' + esc(v.title) + '" width="64" height="64" loading="lazy"><div class="tx"><a href="' + esc(u) + '" target="_blank" rel="noopener"><h3>▶ ' + esc(v.title) + '</h3></a><small>Temi Mills · YouTube</small></div></div>';
  }).join("");
}).catch(function () { $("vidList").innerHTML = '<p class="mut">Watch on <a href="https://www.youtube.com/@temimillsmusic" style="color:var(--brand)">YouTube</a>.</p>'; });

var f = $("subForm");
if (f) f.addEventListener("submit", function (e) {
  e.preventDefault();
  if (!$("sOwn").checked) { $("sMsg").textContent = "Please confirm you own the rights or have permission."; return; }
  var link = $("sLink").value.trim();
  if (!/^https?:\/\//i.test(link)) { $("sMsg").textContent = "Please paste a full link starting with https://"; return; }
  var body = "Artist: " + $("sArtist").value.trim() + "\nSong: " + $("sTitle").value.trim() + "\nLink: " + link + "\nContact: " + $("sMail").value.trim() +
    "\nMessage: " + $("sNote").value.trim() + "\n\nRights: I confirm I own the rights to this song or have permission to share it, and Olificec may feature it.";
  location.href = "mailto:ogmakeway@gmail.com?subject=" + encodeURIComponent("Song submission: " + $("sArtist").value.trim() + " - " + $("sTitle").value.trim()) + "&body=" + encodeURIComponent(body);
  $("sMsg").textContent = "Your email app should open with the details filled in. Tap Send there.";
});

if ("serviceWorker" in navigator) window.addEventListener("load", function () { navigator.serviceWorker.register("/sw.js").catch(function () {}); });
})();
