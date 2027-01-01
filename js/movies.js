/* Olificec Movies page. ES5 only (old phones): featured carousel (auto-advance every 8 s, dots, pauses on touch),
   ranking chips, category tabs, a "Continue watching" row from films opened on this device (localStorage, never sent anywhere),
   and the genre + language filter for "All films". Without JavaScript everything is plain links and scrollable rows. */
(function (w, d) {
  if (!d.getElementById || !d.querySelectorAll) return;
  var LS = null; try { LS = w.localStorage; } catch (e) {}
  function on(el, ev, fn) { if (!el) return; if (el.addEventListener) el.addEventListener(ev, fn, false); else el.attachEvent("on" + ev, fn); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

  /* ---- featured carousel ---- */
  var h = d.getElementById("mxh"), dots = d.getElementById("mxdots"), idx = 0, timer = 0, paused = false;
  function slides() { return h ? h.children.length : 0; }
  function mark(i) { if (!dots) return; var k = dots.children, j; for (j = 0; j < k.length; j++) k[j].className = j === i ? "on" : ""; }
  function go(i) { if (!h || !slides()) return; idx = (i + slides()) % slides(); h.scrollLeft = idx * h.clientWidth; mark(idx); }
  function tick() { if (!paused && !(d.hidden)) go(idx + 1); }
  if (h && slides() > 1) {
    timer = setInterval(tick, 8000);
    on(h, "touchstart", function () { paused = true; });
    on(h, "touchend", function () { setTimeout(function () { paused = false; }, 6000); });
    on(h, "mouseenter", function () { paused = true; }); on(h, "mouseleave", function () { paused = false; });
    on(h, "scroll", function () { var i = Math.round(h.scrollLeft / Math.max(1, h.clientWidth)); if (i !== idx) { idx = i; mark(i); } });
    if (dots) for (var q = 0; q < dots.children.length; q++) (function (n) { on(dots.children[n], "click", function () { go(n); }); })(q);
  }

  /* ---- ranking chips ---- */
  var rk = d.getElementById("mxk");
  on(rk, "click", function (e) {
    var t = e.target || e.srcElement; while (t && t.nodeName !== "A") t = t.parentNode;
    if (!t || !t.getAttribute("data-rk")) return;
    if (e.preventDefault) e.preventDefault();
    var id = t.getAttribute("data-rk"), a = rk.getElementsByTagName("a"), rows = d.querySelectorAll(".mxrk"), i;
    for (i = 0; i < a.length; i++) a[i].className = a[i] === t ? "on" : "";
    for (i = 0; i < rows.length; i++) { rows[i].className = "mxr mxrk" + (rows[i].id === "rk-" + id ? " on" : ""); if (rows[i].id === "rk-" + id) rows[i].scrollLeft = 0; }
    return false;
  });

  /* ---- category tabs: highlight the tapped tab (the link scrolls to its row) ---- */
  var tb = d.getElementById("mxt");
  on(tb, "click", function (e) {
    var t = e.target || e.srcElement; while (t && t.nodeName !== "A") t = t.parentNode;
    if (!t) return; var a = tb.getElementsByTagName("a"), i; for (i = 0; i < a.length; i++) a[i].className = a[i] === t ? "on" : "";
  });

  /* ---- continue watching (this device only) ---- */
  var rec = []; try { rec = JSON.parse((LS && LS.getItem("olf_mv_recent")) || "[]"); } catch (e) { rec = []; }
  if (rec.length && h) {
    var html = "", i;
    for (i = 0; i < rec.length && i < 12; i++) {
      var f = rec[i];
      html += '<a class="mxp2" href="/movie/' + esc(f.s) + '.html#play"><span class="ps"><img src="' + esc(f.i) + '" alt="" loading="lazy" referrerpolicy="no-referrer"><span class="tg' + (f.f ? "" : " w") + '">' + (f.f ? "FREE \u2B07" : "\u25B6 WATCH") + "</span></span><b>" + esc(f.t) + "</b><small>Opened on this device</small></a>";
    }
    var sec = d.createElement("section"); sec.id = "row-continue";
    sec.innerHTML = '<h2>Continue watching <a href="#" id="mxclr">Clear</a></h2><div class="mxr">' + html + "</div>";
    var anchor = d.getElementById("mxdots"); if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(sec, anchor.nextSibling);
    on(d.getElementById("mxclr"), "click", function (e) { if (e.preventDefault) e.preventDefault(); try { LS.removeItem("olf_mv_recent"); } catch (x) {} sec.parentNode.removeChild(sec); });
  }

  /* ---- All films: genre chips + language ---- */
  var box = d.getElementById("mvg"), cnt = d.getElementById("mvcount"), ls = d.getElementById("mvl");
  if (!box) return;
  var chips = box.getElementsByTagName("a"), cards = d.querySelectorAll(".mv[data-g]"), G = "", L = "";
  function apply(scroll) {
    var i, n = 0;
    for (i = 0; i < chips.length; i++) chips[i].className = chips[i].getAttribute("data-g") === G ? "on" : "";
    for (i = 0; i < cards.length; i++) {
      var ok = (!G || (" " + cards[i].getAttribute("data-g") + " ").indexOf(" " + G + " ") >= 0) && (!L || cards[i].getAttribute("data-l") === L);
      cards[i].style.display = ok ? "" : "none"; if (ok) n++;
    }
    if (cnt) cnt.innerHTML = (G || L) ? n + " film" + (n === 1 ? "" : "s") : "";
    var q = []; if (G) q.push("g=" + G); if (L) q.push("l=" + L);
    if (w.history && w.history.replaceState) w.history.replaceState(null, "", (q.length ? "?" + q.join("&") : w.location.pathname) + (scroll ? "#all" : ""));
    if (scroll) { var a = d.getElementById("all"); if (a && a.scrollIntoView) a.scrollIntoView(); }
  }
  on(box, "click", function (e) {
    var t = e.target || e.srcElement; while (t && t.nodeName !== "A") t = t.parentNode;
    if (!t || t.parentNode !== box) return;
    if (e.preventDefault) e.preventDefault(); G = t.getAttribute("data-g") || ""; apply(false); return false;
  });
  if (ls) ls.onchange = function () { L = ls.value; apply(false); };
  var m = /[?&]g=([a-z0-9\-]+)/.exec(w.location.search), m2 = /[?&]l=([a-z0-9\-]+)/.exec(w.location.search);
  if (m) G = m[1]; if (m2) { L = m2[1]; if (ls) ls.value = L; }
  if (m || m2) apply(false);
})(window, document);
