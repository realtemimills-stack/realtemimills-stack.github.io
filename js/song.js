/* Olificec song page: tap-to-load official player (with loading spinner), share buttons, play counter. */
(function () {
  var FS = "https://firestore.googleapis.com/v1/projects/olificec-community/databases/(default)/documents";
  var KEY = "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo";
  function countPlay(slug) {
    try { if (!slug || sessionStorage.getItem("olfp_" + slug)) return; sessionStorage.setItem("olfp_" + slug, "1"); } catch (e) {}
    try {
      fetch(FS + ":commit?key=" + KEY, { method: "POST", headers: { "Content-Type": "application/json" }, keepalive: true,
        body: JSON.stringify({ writes: [{ transform: { document: "projects/olificec-community/databases/(default)/documents/plays/" + slug,
          fieldTransforms: [{ fieldPath: "n", increment: { integerValue: "1" } }] } }] }) })["catch"](function () {});
    } catch (e) {}
  }
  function load(btn) {
    var box = btn.parentNode, h = +btn.getAttribute("data-h");
    var f = document.createElement("iframe");
    f.src = btn.getAttribute("data-embed");
    f.title = btn.getAttribute("aria-label") || "Player";
    f.allow = "autoplay; encrypted-media; picture-in-picture; clipboard-write; fullscreen";
    f.setAttribute("allowfullscreen", "");
    f.referrerPolicy = "strict-origin-when-cross-origin";
    if (h) f.style.height = h + "px"; else { f.style.aspectRatio = "16/9"; f.style.height = Math.round(box.clientWidth * 9 / 16) + "px"; }
    box.className += " ld";
    f.onload = function () { box.className = box.className.replace(/\s*ld\b/, ""); };
    setTimeout(function () { box.className = box.className.replace(/\s*ld\b/, ""); }, 12000);
    box.replaceChild(f, btn);
    var nos = box.querySelector("noscript"); if (nos && nos.parentNode) nos.parentNode.removeChild(nos);
    countPlay(btn.getAttribute("data-slug"));
  }
  var facs = document.querySelectorAll(".fac");
  for (var i = 0; i < facs.length; i++) facs[i].addEventListener("click", function (ev) { if (ev && ev.preventDefault) ev.preventDefault(); load(this); });
  var auds = document.querySelectorAll("audio[data-slug]");
  for (var j = 0; j < auds.length; j++) auds[j].addEventListener("play", function () { countPlay(this.getAttribute("data-slug")); });
  /* Arriving from a "Tap to play" card: get the player ready straight away. */
  if (location.hash === "#play") {
    var first = document.querySelector(".fac");
    if (first) { load(first); first = null; }
    else { var a = document.querySelector(".ofr audio"); if (a) { try { var p = a.play(); if (p && p["catch"]) p["catch"](function () {}); } catch (e) {} } }
    var fr = document.querySelector(".ofr"); if (fr && fr.scrollIntoView) fr.scrollIntoView({ block: "center" });
  }
  var shr = document.querySelector(".shr");
  if (shr) {
    var url = shr.getAttribute("data-url"), title = shr.getAttribute("data-title");
    var cp = shr.querySelector(".cp"), ns = shr.querySelector(".ns");
    if (cp) cp.addEventListener("click", function () {
      var done = function () { cp.textContent = "Link copied ✓"; setTimeout(function () { cp.textContent = "Copy link"; }, 2000); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, function () { prompt("Copy this link:", url); });
      else prompt("Copy this link:", url);
    });
    if (ns && navigator.share) { ns.hidden = false; ns.addEventListener("click", function () { navigator.share({ title: title, url: url })["catch"](function () {}); }); }
  }
})();
