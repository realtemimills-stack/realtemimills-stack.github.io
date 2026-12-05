/* Olificec Music headlines widget. Usage:
   <div id="olificec-widget" data-count="6"></div>
   <script src="https://olificec.dpdns.org/widget.js" async></script> */
(function () {
  var el = document.getElementById("olificec-widget");
  if (!el) { el = document.createElement("div"); el.id = "olificec-widget"; (document.currentScript || document.body).insertAdjacentElement("beforebegin", el); }
  var n = Math.min(Math.max(parseInt(el.getAttribute("data-count") || "6", 10) || 6, 1), 15);
  var thumbs = el.getAttribute("data-thumbs") !== "no";
  var cb = "olificecWidget" + Math.floor(Math.random() * 1e9);
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  el.innerHTML = '<div style="font:14px Arial,Helvetica,sans-serif;border:1px solid #e5e5e5;background:#fff;max-width:420px"><div style="background:#d71920;color:#fff;font-weight:700;padding:8px 10px;text-transform:uppercase">Latest from Olificec Music</div><div class="olw-b" style="padding:6px 10px">Loading…</div><a href="https://olificec.dpdns.org/" target="_blank" rel="noopener" style="display:block;background:#111;color:#fff;text-align:center;padding:6px;font-size:12px;text-decoration:none">More on olificec.dpdns.org »</a></div>';
  window[cb] = function (d) {
    var E = (d.feed && d.feed.entry) || [], h = "";
    E.slice(0, n).forEach(function (e) {
      var u = "#"; (e.link || []).forEach(function (l) { if (l.rel === "alternate") u = l.href; });
      var img = e.media$thumbnail ? e.media$thumbnail.url.replace(/\/s72(-c)?\//, "/w200/") : "";
      h += '<a href="' + esc(u) + '" target="_blank" rel="noopener" style="display:flex;gap:8px;padding:6px 0;border-bottom:1px solid #eee;color:#222;text-decoration:none">' +
        (thumbs && img ? '<img src="' + esc(img) + '" alt="" style="width:64px;height:48px;object-fit:cover;flex:none">' : "") +
        '<span style="line-height:1.3"><b style="font-size:13px">' + esc(e.title.$t) + '</b><br><small style="color:#888">' + new Date(e.published.$t).toDateString() + "</small></span></a>";
    });
    el.querySelector(".olw-b").innerHTML = h || "No posts yet.";
    try { delete window[cb]; } catch (x) { window[cb] = undefined; }
  };
  var s = document.createElement("script");
  s.src = "https://www.blogger.com/feeds/8442382260057193117/posts/default?alt=json-in-script&max-results=" + n + "&callback=" + cb;
  s.async = true; document.body.appendChild(s);
})();
