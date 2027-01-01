/* Olificec back bar + loading line. ES5 only (old phones): no let/const, no arrow functions. */
(function (w, d) {
  var ld = d.getElementById("olf-ld"), tmr = 0, backT = 0;
  function restart(cls) {
    if (!ld) return;
    ld.className = "olf-ld off";
    void ld.offsetWidth; /* reflow so the animation starts again */
    ld.className = "olf-ld " + cls;
  }
  function done() { clearTimeout(tmr); if (ld && ld.className.indexOf("done") < 0) restart("done"); }
  function start() { restart("go"); clearTimeout(tmr); tmr = setTimeout(done, 12000); }
  if (d.readyState === "complete") done();
  else if (w.addEventListener) w.addEventListener("load", done, false);
  if (!w.addEventListener) return;
  w.addEventListener("pageshow", function (e) { clearTimeout(backT); if (e && e.persisted) done(); }, false);
  w.addEventListener("pagehide", function () { clearTimeout(backT); }, false);
  d.addEventListener("click", function (e) {
    var a = e.target;
    while (a && a.nodeName !== "A") a = a.parentNode;
    if (!a || !a.getAttribute) return;
    if (a.getAttribute("data-olf-back") !== null) {
      e.preventDefault();
      start();
      if (w.history && history.length > 1) {
        history.back();
        backT = setTimeout(function () { w.location.href = "/"; }, 900); /* nothing to go back to */
      } else { w.location.href = "/"; }
      return;
    }
    if (e.defaultPrevented || e.button > 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var t = a.getAttribute("target"), href = a.getAttribute("href") || "";
    if ((t && t !== "_self") || a.getAttribute("download") !== null || !href || href.charAt(0) === "#") return;
    if (a.protocol && a.protocol !== "http:" && a.protocol !== "https:") return;
    if (a.hostname && a.hostname !== w.location.hostname) return;
    if (a.pathname === w.location.pathname && a.search === w.location.search && a.hash) return; /* same page jump */
    start();
  }, false);
})(window, document);
/* Olificec search (typo-tolerant suggestions + private on-device history): loaded on every page that has the back bar. */
(function (d) {
  if (!d.createElement || /\/(embed|widget)\.html$/.test(location.pathname) || d.getElementById("olf-search-js")) return;
  var s = d.createElement("script"); s.id = "olf-search-js"; s.src = "/js/olf-search.js?v=2"; s.defer = true;
  (d.head || d.documentElement).appendChild(s);
})(document);
/* Olificec presenter pop-up ("Watch: What is Olificec?") + footer link: site-wide, never in embeds, widgets, ad frames or admin pages. */
(function (w, d) {
  if (!d.createElement || /\/(embed|widget|admin)\.html$/.test(location.pathname) || /^\/(ads|go)\//.test(location.pathname) || d.getElementById("olf-presenter-js")) return;
  try { if (w.self !== w.top) return; } catch (e) { return; }
  var s = d.createElement("script"); s.id = "olf-presenter-js"; s.src = "/js/olf-presenter.js?v=1"; s.defer = true;
  (d.head || d.documentElement).appendChild(s);
})(window, document);
