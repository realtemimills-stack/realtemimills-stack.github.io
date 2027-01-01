/* Olificec Movies: tap the poster to load the player (archive.org / Wikimedia Commons / YouTube embed).
   ES5 only (old phones). Without JavaScript the poster is a plain link to the film on its source site. */
(function (w, d) {
  if (!d.querySelector) return;
  var a = d.querySelector(".mvp a[data-embed]");
  if (!a) return;
  function play(e) {
    if (e && e.preventDefault) e.preventDefault();
    var f = d.createElement("iframe");
    f.src = a.getAttribute("data-embed");
    f.title = a.getAttribute("data-title") || "Film player";
    f.setAttribute("allowfullscreen", "");
    f.setAttribute("webkitallowfullscreen", "");
    f.setAttribute("mozallowfullscreen", "");
    f.setAttribute("allow", "autoplay; fullscreen; encrypted-media; picture-in-picture");
    f.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    a.parentNode.replaceChild(f, a);
    return false;
  }
  if (a.addEventListener) a.addEventListener("click", play, false); else a.onclick = play;
  if (w.location.hash === "#play" && a.scrollIntoView) a.scrollIntoView();
  try { /* "Continue watching" on /movies.html: kept only on this device */
    var ls = w.localStorage, me = { s: a.getAttribute("data-slug"), t: a.getAttribute("data-title"), i: a.getAttribute("data-img"), f: a.getAttribute("data-free") === "1" };
    if (ls && me.s && w.JSON) {
      var list = JSON.parse(ls.getItem("olf_mv_recent") || "[]"), out = [me], k;
      for (k = 0; k < list.length && out.length < 12; k++) if (list[k].s !== me.s) out.push(list[k]);
      ls.setItem("olf_mv_recent", JSON.stringify(out));
    }
  } catch (e) {}
})(window, document);
