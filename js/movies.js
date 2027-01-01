/* Olificec Movies page: genre chips + language filter. ES5 only. Without JavaScript every film is shown and the chips are plain links. */
(function (w, d) {
  if (!d.querySelectorAll) return;
  var box = d.getElementById("mvg"), cnt = d.getElementById("mvcount"), ls = d.getElementById("mvl");
  if (!box) return;
  var chips = box.getElementsByTagName("a"), cards = d.querySelectorAll(".mv[data-g]"), G = "", L = "";
  function apply() {
    var i, n = 0, secs = d.querySelectorAll("#youtube,#free");
    for (i = 0; i < chips.length; i++) chips[i].className = chips[i].getAttribute("data-g") === G ? "on" : "";
    for (i = 0; i < cards.length; i++) {
      var ok = (!G || (" " + cards[i].getAttribute("data-g") + " ").indexOf(" " + G + " ") >= 0) && (!L || cards[i].getAttribute("data-l") === L);
      cards[i].style.display = ok ? "" : "none";
      if (ok) n++;
    }
    for (i = 0; i < secs.length; i++) {
      var vis = 0, cs = secs[i].querySelectorAll(".mv"), j;
      for (j = 0; j < cs.length; j++) if (cs[j].style.display !== "none") vis++;
      secs[i].style.display = vis ? "" : "none";
    }
    if (cnt) cnt.innerHTML = (G || L) ? n + " film" + (n === 1 ? "" : "s") : "";
    var q = []; if (G) q.push("g=" + G); if (L) q.push("l=" + L);
    if (w.history && w.history.replaceState) w.history.replaceState(null, "", q.length ? "?" + q.join("&") : w.location.pathname);
  }
  function pick(e) {
    var t = e.target || e.srcElement;
    while (t && t.nodeName !== "A") t = t.parentNode;
    if (!t || t.parentNode !== box) return;
    if (e.preventDefault) e.preventDefault();
    G = t.getAttribute("data-g") || ""; apply();
    return false;
  }
  if (box.addEventListener) box.addEventListener("click", pick, false); else box.onclick = pick;
  if (ls) ls.onchange = function () { L = ls.value; apply(); };
  var m = /[?&]g=([a-z0-9\-]+)/.exec(w.location.search), m2 = /[?&]l=([a-z0-9\-]+)/.exec(w.location.search);
  if (m) G = m[1]; if (m2) { L = m2[1]; if (ls) ls.value = L; }
  if (m || m2) apply();
})(window, document);
