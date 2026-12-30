/* Olificec artists page: search, genre/region filter, A–Z, and songs approved since the last page build (live from Firestore). */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var q = $("aq"), g = $("ag"), list = $("alist"), none = $("anone"), count = $("acount"), region = "";
  function cards() { return list ? list.querySelectorAll(".sc") : []; }
  function apply() {
    var t = (q.value || "").toLowerCase().trim(), gv = g.value, n = 0, cs = cards();
    for (var i = 0; i < cs.length; i++) {
      var c = cs[i], ok = (!t || c.getAttribute("data-q").indexOf(t) > -1) && (!gv || c.getAttribute("data-g") === gv) && (!region || ("|" + c.getAttribute("data-r") + "|").indexOf("|" + region + "|") > -1);
      c.hidden = !ok; if (ok) n++;
    }
    var filtering = !!(t || gv || region);
    ["featured", "trending", "new", "promoted"].forEach(function (id) { var s = $(id); if (s) s.hidden = filtering; });
    none.hidden = n > 0;
    count.textContent = filtering ? n + " song" + (n === 1 ? "" : "s") + " found" : "";
  }
  var sf = $("asf"); if (sf) sf.addEventListener("submit", function (e) { e.preventDefault(); apply(); });
  var timer;
  q.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(apply, 120); });
  g.addEventListener("change", apply);
  var chips = document.querySelectorAll("#ar .chip");
  for (var i = 0; i < chips.length; i++) chips[i].addEventListener("click", function () {
    for (var j = 0; j < chips.length; j++) chips[j].className = "chip";
    this.className = "chip on"; region = this.getAttribute("data-r"); apply();
  });
  var az = document.querySelectorAll(".az a");
  for (var k = 0; k < az.length; k++) az[k].addEventListener("click", function () { q.value = this.textContent; apply(); });
  var m = /[?&]q=([^&]+)/.exec(location.search);
  if (m) { q.value = decodeURIComponent(m[1].replace(/\+/g, " ")); }
  var rm = /[?&]r=([^&]+)/.exec(location.search);
  if (rm) { var want = rm[1] === "free" ? "Free to download" : decodeURIComponent(rm[1]); for (var c = 0; c < chips.length; c++) if (chips[c].getAttribute("data-r") === want) { chips[c].click(); break; } }
  apply();

  /* Songs approved in admin show here at once; their full page is built automatically within about 30 minutes. */
  if (!window.OLF || !window.fetch) return;
  var have = {}, cs = cards();
  for (var x = 0; x < cs.length; x++) have[cs[x].getAttribute("href").replace(/^\/song\/|\.html(#play)?$/g, "")] = 1;
  var nl = $("newlist"), sk = document.createElement("div");
  sk.className = "sk"; sk.setAttribute("aria-label", "Loading new songs");
  if (nl) nl.insertBefore(sk, nl.firstChild);
  OLF.fsGet("songs?pageSize=100").then(function (d) {
    var fresh = (d.documents || []).map(OLF.fromFs).filter(function (s) { return s.status !== "hidden" && !have[s._id]; });
    fresh.sort(function (a, b) { return a._created < b._created ? 1 : -1; });
    fresh.slice(0, 20).forEach(function (s) {
      var p = OLF.parseLink(s.link); if (!p) return;
      var cover = s.cover || "";
      var img = cover ? '<img src="' + OLF.esc(cover) + '" alt="' + OLF.esc(s.title) + ' cover" width="64" height="64" loading="lazy">' :
        '<span class="ph" style="width:64px;height:64px"><i>' + OLF.esc(s.title) + "</i></span>";
      var html = '<span class="cv">' + img + '</span><span class="tx"><b>' + OLF.esc(s.title) + "</b><small>" + OLF.esc(s.artist) + " · " + OLF.esc(s.genre || "") +
        '</small><span><span class="bdg">New</span>' + (s.promote ? '<span class="bdg">Promoted</span>' : "") + '</span></span><span class="tp" aria-hidden="true">▶ Tap to play</span>';
      [nl, list].forEach(function (box) {
        if (!box) return;
        var a = document.createElement("a");
        a.className = "sc"; a.href = "/play.html?s=" + encodeURIComponent(s._id);
        a.setAttribute("data-g", s.genre || ""); a.setAttribute("data-r", s.region || "");
        a.setAttribute("data-q", (s.artist + " " + s.title + " " + (s.genre || "")).toLowerCase());
        a.innerHTML = html; box.insertBefore(a, box.firstChild);
      });
    });
    apply();
  })["catch"](function () {}).then(function () { if (sk.parentNode) sk.parentNode.removeChild(sk); });
})();
