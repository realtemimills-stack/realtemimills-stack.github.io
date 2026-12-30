/* Olificec news strips: headlines only, each linking to the original publisher. Refreshes from the latest JSON so it stays fresh between page builds. */
(function () {
  var boxes = document.querySelectorAll("[data-news]");
  if (!boxes.length || !window.fetch) return;
  function esc(s) { return String(s || "").replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function ago(d) {
    var t = Date.parse(d); if (!t) return ""; var m = Math.max(1, Math.round((Date.now() - t) / 60000));
    return m < 60 ? m + " min ago" : m < 1440 ? Math.round(m / 60) + " h ago" : Math.round(m / 1440) + " d ago";
  }
  function draw(box, items) {
    var ul = box.querySelector("ul"), max = +box.getAttribute("data-max") || 6;
    if (!ul || !items || !items.length) return;
    ul.innerHTML = items.slice(0, max).map(function (x) {
      if (!/^https:\/\//.test(x.u)) return "";
      return '<li><a href="' + esc(x.u) + '" target="_blank" rel="noopener nofollow">' + esc(x.t) + "</a><small>" + esc(x.s) + " · " + ago(x.d) +
        (x.a ? ' · <a class="na" href="/artist/' + esc(x.a) + '.html">Artist page</a>' : "") + "</small></li>";
    }).join("");
    box.hidden = false;
  }
  for (var i = 0; i < boxes.length; i++) (function (box) {
    var u = box.getAttribute("data-news") + "?t=" + Math.floor(Date.now() / 600000);
    fetch(u).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) { if (d) draw(box, d.items); })["catch"](function () {});
  })(boxes[i]);
})();
