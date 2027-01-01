/* Olificec search: typo-tolerant matching, live suggestions and private on-device history.
   ES5 only (old phones): no let/const, arrow functions or fetch. No libraries, no tracking server:
   history stays in this browser's localStorage ("olf_h") and can be cleared from any search box.
   Keys in /data/search-index.json are precomputed at build time by scripts/build_catalog.py (skey/sphon). */
(function (w, d) {
  if (!d.querySelector || !w.JSON) return;
  var IDX = null, LOADING = false, WAIT = [], LS = null, HKEY = "olf_h";
  try { LS = w.localStorage; LS.setItem("olf_t", "1"); LS.removeItem("olf_t"); } catch (e) { LS = null; }

  /* ---------- text keys (same rules as skey()/sphon() in build_catalog.py) ---------- */
  var ACC = { "à": "a", "á": "a", "â": "a", "ã": "a", "ä": "a", "å": "a", "ç": "c", "è": "e", "é": "e", "ê": "e", "ë": "e", "ì": "i", "í": "i", "î": "i", "ï": "i",
    "ñ": "n", "ò": "o", "ó": "o", "ô": "o", "õ": "o", "ö": "o", "ù": "u", "ú": "u", "û": "u", "ü": "u", "ý": "y", "ÿ": "y", "ẹ": "e", "ọ": "o", "ṣ": "s", "œ": "oe", "æ": "ae" };
  function okey(t) {
    t = String(t || "").toLowerCase();
    if (t.normalize) { try { t = t.normalize("NFD").replace(/[\u0300-\u036f]/g, ""); } catch (e) {} }
    t = t.replace(/[^\u0000-\u007e]/g, function (c) { return ACC[c] || ""; });
    return t.replace(/[^a-z0-9]+/g, "");
  }
  function ophon(k) {
    k = k.replace(/tion/g, "shun").replace(/ph/g, "f").replace(/ck/g, "k").replace(/oo/g, "u").replace(/z/g, "s").replace(/y/g, "i");
    return k.replace(/(.)\1+/g, "$1");
  }
  /* Levenshtein distance with a ceiling: returns max+1 as soon as it cannot be within max */
  function lev(a, b, max) {
    var la = a.length, lb = b.length, i, j, prev, cur, best, t;
    if (Math.abs(la - lb) > max) return max + 1;
    if (!la) return lb; if (!lb) return la;
    prev = []; for (j = 0; j <= lb; j++) prev[j] = j;
    for (i = 1; i <= la; i++) {
      cur = [i]; best = i;
      for (j = 1; j <= lb; j++) {
        t = prev[j - 1] + (a.charCodeAt(i - 1) === b.charCodeAt(j - 1) ? 0 : 1);
        if (prev[j] + 1 < t) t = prev[j] + 1;
        if (cur[j - 1] + 1 < t) t = cur[j - 1] + 1;
        cur[j] = t; if (t < best) best = t;
      }
      if (best > max) return max + 1;
      prev = cur;
    }
    return prev[lb];
  }
  function allowed(q) { return q.length < 3 ? 0 : (q.length <= 5 ? 1 : 2); }
  /* how well query key q matches key k: 100 exact, 90 prefix, 70 inside, 60 sound-alike, 55-45 typo, 0 none */
  function match(q, qp, k, kp) {
    if (!k) return 0;
    if (k === q) return 100;
    if (k.indexOf(q) === 0) return 90;
    if (q.length >= 3 && k.indexOf(q) > 0) return 70;
    if (kp && qp.length >= 3 && (kp === qp || kp.indexOf(qp) === 0)) return 62;
    if (kp && qp.length >= 5 && kp.indexOf(qp) > 0) return 44;
    var m = allowed(q); if (!m) return 0;
    var dd = lev(q, k, m);
    if (dd <= m) return 55 - dd * 5;
    if (k.length > q.length) { dd = lev(q, k.slice(0, q.length), m); if (dd <= m) return 50 - dd * 5; }  /* still typing */
    if (kp) { dd = lev(qp, kp, m); if (dd <= m) return 48 - dd * 5; }
    return 0;
  }

  /* ---------- private history (this device only) ---------- */
  function hist() {
    var h = null;
    if (LS) { try { h = JSON.parse(LS.getItem(HKEY) || "null"); } catch (e) { h = null; } }
    if (!h || typeof h !== "object") h = {};
    h.r = h.r || []; h.a = h.a || {}; h.s = h.s || {};
    return h;
  }
  function saveHist(h) { if (LS) { try { LS.setItem(HKEY, JSON.stringify(h)); } catch (e) {} } }
  function bump(kind, slug, n) {
    if (!slug || !LS) return;
    var h = hist(), m = h[kind], k, keys;
    m[slug] = (m[slug] || 0) + (n || 1);
    keys = []; for (k in m) if (m.hasOwnProperty(k)) keys.push(k);
    if (keys.length > 300) { keys.sort(function (x, y) { return m[x] - m[y]; }); delete m[keys[0]]; }
    saveHist(h);
  }
  function addRecent(q) {
    q = String(q || "").replace(/^\s+|\s+$/g, "").slice(0, 60);
    if (q.length < 2 || !LS) return;
    var h = hist(), r = [q], i;
    for (i = 0; i < h.r.length && r.length < 8; i++) if (okey(h.r[i]) !== okey(q)) r.push(h.r[i]);
    h.r = r; saveHist(h);
  }
  function clearHist() { if (LS) { try { LS.removeItem(HKEY); } catch (e) {} } }
  function hasHist() { var h = hist(), k; if (h.r.length) return true; for (k in h.a) return true; for (k in h.s) return true; return false; }

  /* record what this page is: artist/song opened, plays pressed */
  (function () {
    var m = /^\/(artist|song)\/([a-z0-9-]+)\.html/.exec(w.location.pathname);
    if (m) bump(m[1] === "artist" ? "a" : "s", m[2], 1);
    if (m && m[1] === "song") {
      var by = d.querySelectorAll(".byl a[href^='/artist/']"), i;
      for (i = 0; i < by.length; i++) bump("a", (/\/artist\/([a-z0-9-]+)\.html/.exec(by[i].getAttribute("href")) || [])[1], i ? 0.3 : 0.5);
    }
    d.addEventListener && d.addEventListener("click", function (e) {
      var t = e.target, n = 0;
      while (t && t !== d && n++ < 6) {
        if (t.getAttribute && t.getAttribute("data-slug") && /ap-t|ap-play|play|sc/.test(t.className || "")) { bump("s", t.getAttribute("data-slug"), 2); return; }
        if (t.nodeName === "A" && /\/song\/[a-z0-9-]+\.html#play/.test(t.getAttribute("href") || "")) { bump("s", /\/song\/([a-z0-9-]+)\.html/.exec(t.getAttribute("href"))[1], 1); return; }
        t = t.parentNode;
      }
    }, false);
  })();

  /* ---------- index ---------- */
  function load(cb) {
    if (IDX) { cb(IDX); return; }
    WAIT.push(cb);
    if (LOADING) return;
    LOADING = true;
    var x = new XMLHttpRequest();
    x.open("GET", "/data/search-index.json?v=" + Math.floor(new Date().getTime() / 36e5), true);
    x.onreadystatechange = function () {
      if (x.readyState !== 4) return;
      var j = null;
      try { j = JSON.parse(x.responseText); } catch (e) { j = null; }
      LOADING = false;
      if (!j) { WAIT = []; return; }
      var i, a;
      for (i = 0; i < j.a.length; i++) { a = j.a[i]; a.push(ophon(a[2])); a.push([]); for (var k = 0; k < a[6].length; k++) a[8].push(ophon(a[6][k])); }
      for (i = 0; i < j.s.length; i++) j.s[i].push(ophon(j.s[i][3]));
      j.m = j.m || [];
      for (i = 0; i < j.m.length; i++) j.m[i].push(ophon(j.m[i][3]));  /* movies: [slug, title, year, key, f|y, genre, language, phon] */
      IDX = j;
      var f = WAIT; WAIT = [];
      for (i = 0; i < f.length; i++) f[i](IDX);
    };
    x.send();
  }

  /* search: returns {artists:[[score,row]], songs:[[score,row]], movies:[[score,row]], exact:bool, guess:row|null} */
  function search(qs, na, ns, nm) {
    var q = okey(qs), qp = ophon(q), h = hist(), out = { artists: [], songs: [], movies: [], exact: false, guess: null };
    if (!IDX || q.length < 2) return out;
    var A = IDX.a, S = IDX.s, i, j, r, sc, best, bestD = 99, lim = q.length <= 3;
    for (i = 0; i < A.length; i++) {
      r = A[i]; sc = match(q, qp, r[2], r[7]);
      for (j = 0; j < r[6].length && sc < 90; j++) { var ak = r[6][j], al = match(q, qp, ak, r[8][j]);
        if (al === 100) al = 98; else if (al === 90) al = q.length >= ak.length * 0.6 ? 86 : 0; else if (al === 70 || al === 44) al = 0; else if (al >= 45) al += 5;  /* alias / misspelling */
        if (al > sc) sc = al; }
      if (lim && sc < 90) continue;
      if (sc) {
        if (sc >= 70) out.exact = true;
        out.artists.push([sc + Math.min(8, Math.log(1 + r[5]) * 2) + (h.a[r[0]] ? 12 + Math.min(10, h.a[r[0]] * 2) : 0), r]);
      } else if (q.length >= 4) {
        var dd = lev(q, r[2], 3); if (dd < bestD) { bestD = dd; best = r; }
      }
    }
    var artSet = {};
    for (i = 0; i < out.artists.length; i++) artSet[out.artists[i][1][0]] = out.artists[i][0];
    for (i = 0; i < S.length; i++) {
      r = S[i]; sc = match(q, qp, r[3], r[6]);
      if (!sc && q.length >= 5) { var c = r[4] + r[3]; if (c.indexOf(q) >= 0) sc = 75; }
      var toks = r[5].split(" "), bonus = 0;
      for (j = 0; j < toks.length; j++) { if (artSet[toks[j]]) bonus = Math.max(bonus, artSet[toks[j]] >= 88 ? 40 : 15); if (h.a[toks[j]]) bonus += 4; }
      if (!sc && bonus >= 40) sc = 40;  /* songs by the artist you typed */
      if (lim && sc < 90 && bonus < 40) continue;
      if (!sc) continue;
      if (sc >= 70) out.exact = true;
      out.songs.push([sc + bonus * 0.5 - i / 2000 + (h.s[r[0]] ? 15 + Math.min(10, h.s[r[0]] * 2) : 0), r]);
    }
    var M = IDX.m || [];
    for (i = 0; i < M.length; i++) {
      r = M[i]; sc = match(q, qp, r[3], r[7]);
      if (!sc && q.length >= 4 && okey(r[5]) === q) sc = 50;  /* genre name, e.g. "nollywood" */
      if (!sc || (lim && sc < 90)) continue;
      if (sc >= 70) out.exact = true;
      out.movies.push([sc - i / 5000, r]);
    }
    var by = function (x, y) { return y[0] - x[0]; };
    out.artists.sort(by); out.songs.sort(by); out.movies.sort(by); out.movies = out.movies.slice(0, nm || 4);
    out.artists = out.artists.slice(0, na || 4); out.songs = out.songs.slice(0, ns || 8);
    if (!out.exact) out.guess = out.artists.length && out.artists[0][0] >= 55 ? out.artists[0][1] : (bestD <= Math.max(1, allowed(q)) ? best : null);
    return out;
  }

  /* ---------- UI helpers ---------- */
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function initials(n) {
    var p = String(n).split(/[\s.\-]+/), o = "", i;
    for (i = 0; i < p.length && o.length < 2; i++) if (p[i] && /[a-z0-9]/i.test(p[i].charAt(0))) o += p[i].charAt(0);
    return (o || String(n).charAt(0)).toUpperCase();
  }
  function artistImg(r) {
    return r[4] ? '<img src="' + esc(r[4]) + '" alt="" width="36" height="36" loading="lazy">' : '<span class="os-in">' + esc(initials(r[1])) + "</span>";
  }
  var CSS = ".os-w{position:relative}.os-dd{position:absolute;left:0;right:0;top:100%;z-index:9999;margin-top:4px;background:#17171b;color:#f1f1f1;border:1px solid #2c2c33;border-radius:12px;box-shadow:0 10px 30px rgba(0,0,0,.45);max-height:70vh;overflow-y:auto;text-align:left;font-size:15px}" +
    ".os-dd[hidden]{display:none}.os-h{padding:8px 12px 4px;font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:#a0a3a8}.os-i{display:flex;align-items:center;gap:10px;padding:8px 12px;color:#f1f1f1;text-decoration:none;cursor:pointer;line-height:1.25}" +
    ".os-i:hover,.os-i.on{background:#26262d}.os-i img,.os-in{width:36px;height:36px;border-radius:50%;object-fit:cover;flex:none}.os-in{display:inline-flex;align-items:center;justify-content:center;background:#2a2a31;color:#f5c542;font-weight:700;font-size:14px}" +
    ".os-s img{border-radius:6px}.os-i small{display:block;color:#a0a3a8;font-size:12px}.os-i b{font-weight:600}.os-dym{padding:8px 12px;color:#f5c542}.os-ft{display:flex;justify-content:space-between;gap:8px;padding:8px 12px;font-size:12px;color:#a0a3a8;border-top:1px solid #2c2c33}" +
    ".os-ft a,.os-ft button{color:#f5c542;background:none;border:0;padding:0;font:inherit;cursor:pointer;text-decoration:underline}.os-q{width:36px;text-align:center;flex:none;color:#a0a3a8}" +
    ".fy-row{display:flex;gap:10px;overflow-x:auto;padding-bottom:4px}.fy-c{flex:none;width:120px;text-decoration:none;color:inherit;font-size:13px}.fy-c img,.fy-c .os-in{width:120px;height:120px;border-radius:10px;object-fit:cover;display:flex;font-size:34px}.fy-c.ar img,.fy-c.ar .os-in{border-radius:50%}.fy-c b{display:block;margin-top:4px;line-height:1.25}.fy-c small{color:#8a8d91}";
  function addCss() { if (d.getElementById("os-css")) return; var s = d.createElement("style"); s.id = "os-css"; s.appendChild(d.createTextNode(CSS)); (d.head || d.body).appendChild(s); }

  function attach(inp) {
    if (inp.getAttribute("data-os")) return;
    inp.setAttribute("data-os", "1"); inp.setAttribute("autocomplete", "off");
    inp.setAttribute("role", "combobox"); inp.setAttribute("aria-autocomplete", "list"); inp.setAttribute("aria-expanded", "false");
    var host = inp.parentNode;
    if (host.className.indexOf("os-w") < 0) host.className += " os-w";
    var dd = d.createElement("div"), id = "osdd" + Math.floor(Math.random() * 1e6), tmr = 0, sel = -1, items = [];
    dd.className = "os-dd"; dd.id = id; dd.setAttribute("role", "listbox"); dd.setAttribute("hidden", "");
    host.appendChild(dd); inp.setAttribute("aria-controls", id);
    function isOpen() { return !dd.hasAttribute("hidden"); }
    function close() { dd.setAttribute("hidden", ""); sel = -1; inp.setAttribute("aria-expanded", "false"); }
    function open() { dd.removeAttribute("hidden"); inp.setAttribute("aria-expanded", "true"); }
    function mark() { for (var i = 0; i < items.length; i++) items[i].className = items[i].className.replace(/ on\b/g, "") + (i === sel ? " on" : ""); if (items[sel] && items[sel].scrollIntoView) items[sel].scrollIntoView(false); }
    function render(html) { dd.innerHTML = html; items = dd.querySelectorAll(".os-i"); sel = -1; if (html) open(); else close(); }
    function foot() { return '<div class="os-ft"><a href="/search.html' + (inp.value ? "?q=" + encodeURIComponent(inp.value) : "") + '">All results</a><button type="button" class="os-clr">Clear my history</button></div>'; }
    function empty() {
      var h = hist(), html = "", i;
      if (h.r.length) { html += '<div class="os-h">Recent searches</div>'; for (i = 0; i < h.r.length && i < 5; i++) html += '<a class="os-i os-r" role="option" href="/search.html?q=' + encodeURIComponent(h.r[i]) + '" data-q="' + esc(h.r[i]) + '"><span class="os-q">↺</span><span>' + esc(h.r[i]) + "</span></a>"; }
      load(function (ix) {
        var t = ix.t || [], html2 = html;
        if (t.length) { html2 += '<div class="os-h">Trending searches</div>'; for (i = 0; i < t.length && i < 6; i++) html2 += '<a class="os-i os-r" role="option" href="/search.html?q=' + encodeURIComponent(t[i]) + '" data-q="' + esc(t[i]) + '"><span class="os-q">↗</span><span>' + esc(t[i]) + "</span></a>"; }
        if (!inp.value && d.activeElement === inp) render(html2 + foot());
      });
      if (html) render(html + foot());
    }
    function suggest() {
      var v = inp.value;
      if (okey(v).length < 2) { if (!v) empty(); else close(); return; }
      load(function () {
        if (inp.value !== v) return;
        var r = search(v, 4, 8), html = "", i, n = 0, a, s;
        if (r.artists.length) { html += '<div class="os-h">Artists</div>'; for (i = 0; i < r.artists.length; i++) { a = r.artists[i][1]; n++; html += '<a class="os-i" role="option" href="/artist/' + a[0] + '.html" data-q="' + esc(a[1]) + '">' + artistImg(a) + "<span><b>" + esc(a[1]) + "</b><small>" + a[5] + " song" + (a[5] === 1 ? "" : "s") + "</small></span></a>"; } }
        var room = Math.max(3, 8 - n);
        if (r.songs.length) { html += '<div class="os-h">Songs</div>'; for (i = 0; i < r.songs.length && i < room; i++) { s = r.songs[i][1]; html += '<a class="os-i os-s" role="option" href="/song/' + s[0] + '.html" data-q="' + esc(s[1]) + '"><span class="os-in">♪</span><span><b>' + esc(s[1]) + "</b><small>" + esc(s[2]) + "</small></span></a>"; } }
        if (r.movies.length) { html += '<div class="os-h">Movies</div>'; for (i = 0; i < r.movies.length && i < 4; i++) { s = r.movies[i][1]; html += '<a class="os-i os-s" role="option" href="/movie/' + s[0] + '.html" data-q="' + esc(s[1]) + '"><span class="os-in">&#127916;</span><span><b>' + esc(s[1]) + "</b><small>Movie" + (s[2] ? " · " + s[2] : "") + (s[6] && s[6] !== "English" ? " · " + s[6] : "") + (s[4] === "f" ? " · free download" : " · watch free") + "</small></span></a>"; } }
        if (!r.exact && r.guess) html = '<div class="os-dym">Did you mean <a class="os-i" style="display:inline;padding:0;color:#f5c542" href="/artist/' + r.guess[0] + '.html" data-q="' + esc(r.guess[1]) + '"><b>' + esc(r.guess[1]) + "</b></a>?</div>" + html;
        render(html ? html + foot() : '<div class="os-dym">No match yet. Keep typing or press Enter.</div>');
      });
    }
    inp.addEventListener("input", function () { clearTimeout(tmr); tmr = setTimeout(suggest, 140); }, false);
    inp.addEventListener("focus", function () { if (!inp.value) empty(); else suggest(); load(function () {}); }, false);
    inp.addEventListener("keydown", function (e) {
      var k = e.keyCode;
      if (!isOpen() || !items.length) { if (k === 13 && inp.value) addRecent(inp.value); return; }
      if (k === 40) { sel = (sel + 1) % items.length; mark(); e.preventDefault(); }
      else if (k === 38) { sel = sel <= 0 ? items.length - 1 : sel - 1; mark(); e.preventDefault(); }
      else if (k === 27) { close(); }
      else if (k === 13) {
        addRecent(inp.value);
        if (sel >= 0 && items[sel]) { e.preventDefault(); w.location.href = items[sel].getAttribute("href"); }
      }
    }, false);
    dd.addEventListener("mousedown", function (e) { e.preventDefault(); }, false);  /* keep focus so the tap lands */
    dd.addEventListener("click", function (e) {
      var t = e.target;
      while (t && t !== dd) {
        if (t.className && /os-clr/.test(t.className)) { clearHist(); render(""); empty(); return; }
        if (t.nodeName === "A" && t.className.indexOf("os-i") >= 0) { addRecent(/os-r/.test(t.className) ? t.getAttribute("data-q") : inp.value || t.getAttribute("data-q")); return; }
        t = t.parentNode;
      }
    }, false);
    inp.addEventListener("blur", function () { setTimeout(close, 150); }, false);
    if (inp.form) inp.form.addEventListener("submit", function () { addRecent(inp.value); }, false);
  }

  /* ---------- "For you" row on the home page (only when this device has history) ---------- */
  function forYou() {
    if (!/^\/(index\.html)?$/.test(w.location.pathname) || !hasHist() || d.getElementById("forYou")) return;
    load(function (ix) {
      var h = hist(), A = {}, i, j, cards = "", n = 0, seen = {};
      for (i = 0; i < ix.a.length; i++) A[ix.a[i][0]] = ix.a[i];
      var topA = []; for (var k in h.a) if (h.a.hasOwnProperty(k) && A[k]) topA.push(k);
      topA.sort(function (x, y) { return h.a[y] - h.a[x]; });
      for (i = 0; i < topA.length && n < 4; i++) { var a = A[topA[i]]; cards += '<a class="fy-c ar" href="/artist/' + a[0] + '.html">' + (a[4] ? '<img src="' + esc(a[4]) + '" alt="" loading="lazy">' : '<span class="os-in">' + esc(initials(a[1])) + "</span>") + "<b>" + esc(a[1]) + "</b><small>Artist</small></a>"; n++; }
      var want = {}; for (i = 0; i < topA.length && i < 8; i++) want[topA[i]] = 8 - i;
      var sc = [];
      for (i = 0; i < ix.s.length; i++) {
        var s = ix.s[i], t = s[5].split(" "), v = 0;
        for (j = 0; j < t.length; j++) if (want[t[j]]) v += want[t[j]];
        if (h.s[s[0]]) v = v ? v - 1 : 0;  /* new songs by artists you like first */
        if (v) sc.push([v - i / 5000, s]);
      }
      sc.sort(function (x, y) { return y[0] - x[0]; });
      for (i = 0; i < sc.length && n < 14; i++) { var s2 = sc[i][1]; if (seen[s2[0]]) continue; seen[s2[0]] = 1; cards += '<a class="fy-c" href="/song/' + s2[0] + '.html#play"><span class="os-in">♪</span><b>' + esc(s2[1]) + "</b><small>" + esc(s2[2]) + "</small></a>"; n++; }
      if (!n) return;
      addCss();
      var sec = d.createElement("section");
      sec.className = "card pad"; sec.id = "forYou";
      sec.innerHTML = '<h2>For you <small class="mut" style="font-size:12px">(from what you opened on this device)</small></h2><div class="fy-row">' + cards + '</div><p class="mut small" style="margin:6px 0 0">Kept only on this phone or computer. <a href="#" id="fyClear">Clear my history</a></p>';
      var after = d.getElementById("promoted") || d.querySelector("main .card");
      if (after && after.parentNode) after.parentNode.insertBefore(sec, after.nextSibling); else return;
      d.getElementById("fyClear").onclick = function (e) { e.preventDefault(); clearHist(); sec.parentNode.removeChild(sec); };
      /* song thumbnails from the song list are not in the index; use YouTube art when the page has it */
    });
  }

  function init() {
    addCss();
    var ins = d.querySelectorAll("input[type=search],input#q,input#aq,input[data-olf-search]"), i;
    for (i = 0; i < ins.length; i++) attach(ins[i]);
    forYou();
  }
  w.OlfSearch = { okey: okey, ophon: ophon, lev: lev, load: load, search: search, addRecent: addRecent, clear: clearHist, hist: hist };
  if (d.readyState === "loading") d.addEventListener("DOMContentLoaded", init, false); else init();
})(window, document);
