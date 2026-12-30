/* Live Olificec play counts (anonymous counts of real plays on Olificec, not YouTube views). */
(function () {
  var els = document.querySelectorAll("[data-plays]");
  if (!els.length || !window.fetch) return;
  var FS = "https://firestore.googleapis.com/v1/projects/olificec-community/databases/(default)/documents/plays/";
  var KEY = "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo";
  Array.prototype.slice.call(els, 0, 30).forEach(function (el) {
    fetch(FS + encodeURIComponent(el.getAttribute("data-plays")) + "?key=" + KEY).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
      var n = d && d.fields && d.fields.n ? +d.fields.n.integerValue : 0;
      if (!n) return;
      var rest = el.textContent.indexOf(" · ") > -1 ? el.textContent.slice(el.textContent.indexOf(" · ")) : "";
      el.textContent = n.toLocaleString("en") + " Olificec play" + (n === 1 ? "" : "s") + rest;
    })["catch"](function () {});
  });
})();
