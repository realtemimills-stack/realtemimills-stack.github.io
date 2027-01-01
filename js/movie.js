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
})(window, document);
