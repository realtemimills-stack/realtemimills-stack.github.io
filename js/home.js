/* olf-compat: tiny shims so old Android browsers (Chrome 37+, UC, KaiOS) run this file */
(function(){if(window.NodeList&&!NodeList.prototype.forEach)NodeList.prototype.forEach=Array.prototype.forEach;
var E=window.Element&&Element.prototype;if(E&&!E.matches)E.matches=E.msMatchesSelector||E.webkitMatchesSelector;
if(E&&!E.closest)E.closest=function(s){var n=this;while(n&&n.nodeType===1){if(n.matches(s))return n;n=n.parentNode}return null};
if(E&&!E.remove)E.remove=function(){if(this.parentNode)this.parentNode.removeChild(this)};
if(!window.fetch&&window.Promise&&window.XMLHttpRequest)window.fetch=function(u){return new Promise(function(ok,no){var x=new XMLHttpRequest();x.open("GET",u,true);
x.onload=function(){var t=x.responseText;ok({ok:x.status>=200&&x.status<300,status:x.status,json:function(){return Promise.resolve(JSON.parse(t))},text:function(){return Promise.resolve(t)}})};
x.onerror=function(){no(new TypeError("network"))};x.send()})};})();
/* Olificec homepage feed. Everything is same-origin JSON; the Blogger feed is only a late fallback. */
(function () {
if (!window.Promise || !window.fetch || !document.querySelector) { // very old browser: show the plain list instead of the live feed
  var bb = document.getElementById("olfBasic"), fa = document.getElementById("feedA");
  if (bb) bb.hidden = false; if (fa) { fa.style.display = "none"; } return;
}
var BLOG_HTTPS = false; // switches on by itself once https://www.olificec.dpdns.org has a working certificate
function $(i) { return document.getElementById(i); }
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
function md(s) { return esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\n/g, "<br>"); }
function okUrl(u) { u = String(u || "").trim(); return /^(https?:|mailto:|tel:|\/|#)/i.test(u) && !/^javascript:/i.test(u) ? u : ""; }
function blogUrl(u) { u = String(u || ""); return BLOG_HTTPS ? u : u.replace(/^https:\/\/www\.olificec\.dpdns\.org\//, "http://www.olificec.dpdns.org/"); }
function iso(v) {
  var t = Date.parse(v); if (!isNaN(t)) return t;
  var m = /(\d{4})-(\d\d)-(\d\d)(?:[ T](\d{1,2}):(\d\d)(?:\s*(AM|PM))?)?/i.exec(String(v || ""));
  if (!m) return 0;
  var h = +(m[4] || 0); if (m[6]) h = h % 12 + (/pm/i.test(m[6]) ? 12 : 0);
  return Date.UTC(+m[1], m[2] - 1, +m[3], h + 5, +(m[5] || 0)); // feed times are US Eastern (UTC-5 in winter)
}
function ago(ts) {
  if (!ts) return "";
  var m = Math.round((Date.now() - ts) / 60000);
  if (m < 1) return "Just now"; if (m < 60) return m + " min"; if (m < 1440) return Math.round(m / 60) + " h";
  if (m < 10080) return Math.round(m / 1440) + " d";
  return new Date(ts).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}
function get(u) { return fetch(u, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw 0; return r.json(); }); }
var IC = {
  like: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/></svg>',
  cmt: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z"/></svg>',
  shr: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 5l6 6-6 6M20 11H9a5 5 0 0 0-5 5v2"/></svg>'
};
var liked = {}; try { liked = JSON.parse(localStorage.getItem("olf_likes") || "{}"); } catch (e) {}
function q(s) { return encodeURIComponent(s); }
function shareRow(u, t) {
  return '<div class="share">' +
    '<a class="s-wa" target="_blank" rel="noopener" href="https://wa.me/?text=' + q(t + " " + u) + '">WhatsApp</a>' +
    '<a class="s-x" target="_blank" rel="noopener" href="https://twitter.com/intent/tweet?text=' + q(t) + "&url=" + q(u) + '">X</a>' +
    '<a class="s-fb" target="_blank" rel="noopener" href="https://www.facebook.com/sharer/sharer.php?u=' + q(u) + '">Facebook</a>' +
    '<a class="s-tg" target="_blank" rel="noopener" href="https://t.me/share/url?url=' + q(u) + "&text=" + q(t) + '">Telegram</a>' +
    '<button class="s-cp" type="button" data-u="' + esc(u) + '">Copy link</button></div>';
}
window.share = function (p) { return shareRow(p.u, String(p.t).replace(/<[^>]*>/g, "")); };

var FEED = { site: [], blog: [], yt: [] }, first = true;
function post(p, i) {
  var ext = /^https?:/.test(p.u) && p.u.indexOf(location.origin) !== 0;
  var tgt = ext ? ' target="_blank" rel="noopener"' : "";
  var img = p.img ? '<a class="post-img" href="' + esc(p.u) + '"' + tgt + '><img src="' + esc(p.img) + '" alt="' + esc(p.t) + '" width="640" height="360"' + (i === 0 ? ' fetchpriority="high"' : ' loading="lazy"') + ' decoding="async" referrerpolicy="no-referrer"></a>' : "";
  var on = liked[p.u] ? " liked" : "";
  return '<article class="card"><div class="post-hd"><span class="av" aria-hidden="true">' + (p.av ? '<img src="' + esc(p.av) + '" alt="" width="40" height="40">' : "O") + '</span><div class="who"><b>' + esc(p.by) + '</b><span>' + esc(ago(p.ts)) + (p.kind ? " · " + esc(p.kind) : "") + '</span></div></div>' +
    '<div class="post-tx">' + (p.tag ? '<span class="tag">' + esc(p.tag) + "</span>" : "") + '<a href="' + esc(p.u) + '"' + tgt + '><h2>' + esc(p.t) + "</h2></a>" + (p.x ? "<p>" + (p.md ? md(p.x) : esc(p.x)) + "</p>" : "") + "</div>" + img +
    '<div class="acts"><button type="button" class="lk' + on + '" data-u="' + esc(p.u) + '" aria-pressed="' + (on ? "true" : "false") + '">' + IC.like + "Like</button>" +
    '<a href="' + esc(p.c || "/community.html") + '"' + (/^https?:/.test(p.c || "") ? ' target="_blank" rel="noopener"' : "") + ">" + IC.cmt + "Comment</a>" +
    '<button type="button" class="sh" data-u="' + esc(p.u) + '" data-t="' + esc(p.t) + '">' + IC.shr + "Share</button></div>" + shareRow(p.u, p.t) + "</article>";
}
function drawFeed() {
  var A = $("feedA"); if (A) A.style.minHeight = "";
  var all = FEED.site.concat(FEED.blog, FEED.yt).sort(function (a, b) { return (b.pin ? 1 : 0) - (a.pin ? 1 : 0) || b.ts - a.ts; });
  var seen = {}, list = all.filter(function (p) { if (seen[p.u + p.t]) return false; seen[p.u + p.t] = 1; return true; }).slice(0, 24);
  if (!list.length) return;
  $("feedA").innerHTML = list.slice(0, 3).map(post).join("");
  $("feedB").innerHTML = list.slice(3).map(function (p, i) { return post(p, i + 3); }).join("");
}
document.addEventListener("click", function (e) {
  var t = e.target.closest ? e.target : null; if (!t) return;
  var cp = t.closest(".s-cp");
  if (cp) { e.preventDefault(); var u = cp.getAttribute("data-u");
    (navigator.clipboard ? navigator.clipboard.writeText(u) : Promise.reject()).then(function () { cp.textContent = "Copied!"; }, function () { prompt("Copy this link:", u); });
    setTimeout(function () { cp.textContent = "Copy link"; }, 1500); return; }
  var lk = t.closest(".acts .lk");
  if (lk) { var k = lk.getAttribute("data-u"); if (liked[k]) delete liked[k]; else liked[k] = 1;
    lk.classList.toggle("liked", !!liked[k]); lk.setAttribute("aria-pressed", liked[k] ? "true" : "false");
    try { localStorage.setItem("olf_likes", JSON.stringify(liked)); } catch (x) {} return; }
  var sh = t.closest(".acts .sh");
  if (sh) { var row = sh.parentNode.nextElementSibling;
    if (navigator.share && /Android|iPhone|iPad/i.test(navigator.userAgent)) { navigator.share({ title: sh.getAttribute("data-t"), url: sh.getAttribute("data-u") }).catch(function () {}); return; }
    if (row) row.classList.toggle("open"); }
});

/* Blog posts */
function blogItems(P) {
  return P.map(function (p) { var u = blogUrl(p.url);
    return { t: p.title, u: u, img: String(p.image || "").replace(/^https:\/\/(img\.youtube\.com|i\d?\.ytimg\.com)\/vi\/([\w-]+)\/(hq|sd|maxres)default\.jpg$/, "https://i.ytimg.com/vi/$2/mqdefault.jpg"), x: p.excerpt || "", ts: iso(p.published), by: "Olificec Music", kind: "Blog", tag: (p.labels || [])[0] || "", c: u + "#comments" }; });
}
function paintBlog(items) {
  FEED.blog = items; drawFeed();
  $("recent").innerHTML = items.slice(0, 8).map(function (p) { return '<li><a href="' + esc(p.u) + '">' + esc(p.t) + "</a></li>"; }).join("");
  window.olfTickB = items.slice(0, 6).map(function (p) { return '<a class="chip" href="' + esc(p.u) + '">' + esc(p.t) + "</a>"; }).join(""); paintTick();
}
window.render = function (d) { // Blogger JSONP fallback
  var E = (d.feed.entry || []).map(function (e) { var u = "#"; (e.link || []).forEach(function (l) { if (l.rel === "alternate") u = l.href; });
    var im = e.media$thumbnail ? e.media$thumbnail.url.replace(/\/s72(-c)?\//, "/w640/") : "";
    return { title: e.title.$t, url: u, image: im, excerpt: "", published: e.published.$t, labels: (e.category || []).map(function (c) { return c.term; }) }; });
  if (E.length) paintBlog(blogItems(E));
};
get("/data/blog.json").then(function (j) { if (!j.posts || !j.posts.length) throw 0; paintBlog(blogItems(j.posts)); }).catch(function () {
  function b() { var s = document.createElement("script"); s.async = true; s.src = "https://www.blogger.com/feeds/8442382260057193117/posts/default?alt=json-in-script&max-results=12&callback=render"; document.body.appendChild(s); }
  if (document.readyState === "complete") setTimeout(b, 500); else window.addEventListener("load", function () { setTimeout(b, 500); });
});

/* YouTube */
get("/data/youtube.json").then(function (j) {
  FEED.yt = (j.videos || []).slice(0, 6).map(function (v) {
    var u = /^https:\/\/(www\.)?youtube\.com\//.test(v.url) ? v.url : "https://www.youtube.com/watch?v=" + encodeURIComponent(v.id);
    return { t: v.title, u: u, img: "https://i.ytimg.com/vi/" + encodeURIComponent(v.id) + "/mqdefault.jpg", x: "", ts: iso(v.published), by: "Temi Mills", av: "/images/temi-mills-144.jpg", kind: "Video", tag: "Video", c: u };
  });
  drawFeed();
}).catch(function () {});

/* Site settings (editable in the editor) */
function paintTick() { var e = $("tick"); if (!e) return; var L = '<span class="chip lab" id="olfTickLabel">' + esc(window.olfTickL || "Trending") + "</span>"; e.innerHTML = L + (window.olfTickA || "") + (window.olfTickB || '<a class="chip" href="/news.html">Top entertainment news</a><a class="chip" href="/music-hub.html">Olificec Hot 10</a>'); }
function txt(i, v) { var e = $(i); if (e && v != null && v !== "") e.textContent = v; }
function a(l, u, cls) { u = okUrl(u); return u ? '<a class="' + (cls || "btn") + '" href="' + esc(u) + '"' + (/^https?:/i.test(u) ? ' target="_blank" rel="noopener"' : "") + ">" + esc(l) + "</a>" : ""; }
function pd(d) { var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(String(d || "")); return m ? new Date(+m[1], m[2] - 1, +m[3]) : new Date(d); }
get("/data/site.json").then(function (d) {
  txt("olfTop", d.top_bar_text && d.top_bar_text.length > 30 ? d.top_bar_text : null);
  var an = d.announcement || {}; window.olfTickL = an.label || "Trending";
  if (an.text) { var u = okUrl(an.link); window.olfTickA = u ? '<a class="chip" href="' + esc(u) + '">📣 ' + esc(an.text) + "</a>" : '<span class="chip">📣 ' + esc(an.text) + "</span>"; }
  paintTick();
  var h = d.hero || {}, H = $("olfHero");
  if (H && h.show && h.headline) { H.innerHTML = (okUrl(h.image) ? '<div class="post-img"><img src="' + esc(h.image) + '" alt="' + esc(h.headline) + '" width="640" height="360"></div>' : "") + '<div class="pad"><h2>' + esc(h.headline) + "</h2>" + (h.subtitle ? '<p style="margin:0 0 8px">' + md(h.subtitle) + "</p>" : "") + (h.button_text ? a(h.button_text, h.button_link) : "") + "</div>"; H.hidden = false; }
  var f = d.featured_artist || {};
  txt("olfArtH", f.heading);
  if (f.image != null) { var im = $("olfArtImg"); if (im) {
    if (!f.image) im.style.display = "none";
    else if (!/\/images\/temi-mills(-400)?\.jpg$/.test(f.image)) { var srcEl = im.parentNode && im.parentNode.querySelector("source"); if (srcEl) srcEl.parentNode.removeChild(srcEl); im.src = f.image; im.alt = f.name || "Featured artist"; } } }
  if (f.name || f.text) $("olfArtP").innerHTML = (f.name ? "<b>" + esc(f.name) + "</b>" + (f.text ? " - " : "") : "") + md(f.text || "");
  if (f.buttons && f.buttons.length) $("olfArtBtns").innerHTML = f.buttons.map(function (b, i) { return a(b.label, b.link, i ? "btn g" : "btn"); }).join("");
  var sb = d.sidebar || {}, c = sb.community || {}, sh = sb.share || {}, ad = sb.advertise || {};
  txt("olfComH", c.title); txt("olfComP", c.text); if (c.button_text) { var b = $("olfComB"); b.textContent = c.button_text; if (okUrl(c.button_link)) b.href = c.button_link; }
  txt("olfShH", sh.title); txt("olfShP", sh.text);
  txt("olfAdH", ad.title); txt("olfAdP", ad.text); if (ad.button_text) { var b2 = $("olfAdB"); b2.textContent = ad.button_text; if (okUrl(ad.button_link)) b2.href = ad.button_link; }
  var n = d.news || {};
  if (n.show && n.items && n.items.length) {
    FEED.site = n.items.map(function (p, i) { var u = okUrl(p.link) || "/#main";
      return { t: p.title, u: u, img: okUrl(p.image), x: p.text || "", md: true, ts: p.date ? pd(p.date).getTime() + 12 * 36e5 : Date.now() - i, by: n.heading || "Olificec News", kind: "Announcement", tag: "Olificec", c: "/community.html" }; });
    drawFeed();
  }
  var s = d.featured_songs || {}, S = $("olfSongs");
  if (S && s.show && s.songs && s.songs.length) {
    S.innerHTML = "<h2>" + esc(s.heading || "Featured Songs") + '<a href="/music-hub.html">Music Hub</a></h2>' + s.songs.map(function (x) {
      return '<div class="song">' + (okUrl(x.cover) ? '<img src="' + esc(x.cover) + '" alt="' + esc(x.title) + ' cover" width="64" height="64" loading="lazy">' : "") + '<div class="tx"><h3>' + esc(x.title) + (x.artist ? ' <small class="mut">· ' + esc(x.artist) + "</small>" : "") + "</h3>" + (okUrl(x.audio) ? '<audio controls preload="none" src="' + esc(x.audio) + '"></audio>' : "") + (x.link ? a("Listen / Buy", x.link, "btn g") : "") + "</div></div>";
    }).join(""); S.hidden = false; }
  var ev = d.events || {}, V = $("olfEvents"), t0 = new Date(); t0.setHours(0, 0, 0, 0);
  var items = (ev.items || []).filter(function (x) { var t = pd(x.date); return !x.date || isNaN(t) || t >= t0; });
  if (V && ev.show !== false && items.length) {
    V.innerHTML = items.map(function (x) { var t = pd(x.date);
      var dt = isNaN(t) ? esc(x.date || "") : t.toLocaleDateString("en-GB", { day: "numeric" }) + "<br><small>" + t.toLocaleDateString("en-GB", { month: "short" }).toUpperCase() + "</small>";
      return '<div class="ev"><div class="dt">' + dt + "</div><div><h3>" + esc(x.title) + "</h3>" + (x.venue ? "<p>📍 " + esc(x.venue) + "</p>" : "") + (x.time ? "<p>🕒 " + esc(x.time) + "</p>" : "") + (x.details ? "<p>" + md(x.details) + "</p>" : "") + (x.link ? a(x.link_text || "Details", x.link, "btn g") : "") + "</div></div>"; }).join("");
  }
  var fx = "", ct = d.contact || {};
  if (d.show_social_in_footer && d.social_links) fx += "<div>" + d.social_links.map(function (x) { var u = okUrl(x.url); return u ? '<a href="' + esc(u) + '" target="_blank" rel="noopener">' + esc(x.name) + "</a>" : ""; }).join("") + "</div>";
  if (ct.show_in_footer) fx += "<p>" + [ct.location ? esc(ct.location) : "", ct.email ? '<a href="mailto:' + esc(ct.email) + '">' + esc(ct.email) + "</a>" : "", ct.phone ? '<a href="tel:' + esc(ct.phone.replace(/\s/g, "")) + '">' + esc(ct.phone) + "</a>" : ""].filter(Boolean).join(" · ") + "</p>";
  if (fx) $("olfFootExtra").innerHTML = fx;
  txt("olfFoot", d.footer_text);
}).catch(function () {});

/* Around Naija Music headlines (saved copy, refreshed every 6 hours) */
(function () {
  var box = $("naijaList"); if (!box) return;
  get("/data/naija-news.json").then(function (j) {
    var items = (j.items || []).filter(function (p) { return /^https:\/\//.test(p.u || ""); }).slice(0, 8);
    if (!items.length) throw 0;
    box.innerHTML = items.map(function (p) {
      return '<div class="row">' + (p.i && /^https:/.test(p.i) ? '<img src="' + esc(p.i) + '" alt="' + esc(p.t) + '" width="64" height="64" loading="lazy" decoding="async" referrerpolicy="no-referrer">' : "") + '<div class="tx"><a href="' + esc(p.u) + '" target="_blank" rel="noopener nofollow"><h3>' + esc(p.t) + '</h3></a><small><span class="src">' + esc(p.s) + "</span>" + esc(ago((p.ts || 0) * 1000)) + "</small></div></div>";
    }).join("");
    box.querySelectorAll("img").forEach(function (im) { im.addEventListener("error", function () { im.remove(); }); });
  }).catch(function () { $("around").style.display = "none"; });
})();

/* Install the Olificec app (PWA) */
(function () {
  var btn = $("olfInstall"), tip = $("olfIos"), deferred = null; if (!btn) return;
  var standalone = (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) || navigator.standalone;
  if (standalone) return;
  window.addEventListener("beforeinstallprompt", function (e) { e.preventDefault(); deferred = e; btn.hidden = false; });
  if (/iphone|ipad|ipod/i.test(navigator.userAgent)) btn.hidden = false;
  btn.addEventListener("click", function () {
    if (deferred) { deferred.prompt(); var c = deferred.userChoice; deferred = null; if (c && c.then) c.then(function () { btn.hidden = true; }); return; }
    if (tip) tip.hidden = !tip.hidden;
  });
  window.addEventListener("appinstalled", function () { btn.hidden = true; if (tip) tip.hidden = true; });
})();
/* Blog host HTTPS probe: when the blog's certificate works, every post link upgrades to https */
(function () { var im = new Image(); im.onload = function () { if (BLOG_HTTPS) return; BLOG_HTTPS = true;
  document.querySelectorAll('a[href^="http://www.olificec.dpdns.org/"]').forEach(function (a) { a.href = a.getAttribute("href").replace(/^http:/, "https:"); });
  FEED.blog.forEach(function (p) { p.u = p.u.replace(/^http:/, "https:"); p.c = p.c.replace(/^http:/, "https:"); }); };
  im.src = "https://www.olificec.dpdns.org/favicon.ico?probe=" + Date.now(); })();
if ("serviceWorker" in navigator) window.addEventListener("load", function () { navigator.serviceWorker.register("/sw.js").catch(function () {}); });
})();
