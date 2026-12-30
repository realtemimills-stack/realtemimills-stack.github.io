/* Olificec artist page: tap a song to play its official player in the sticky mini-player, big Play, Follow (saved on this phone), Share, play counter. */
(function () {
  var FS = "https://firestore.googleapis.com/v1/projects/olificec-community/databases/(default)/documents";
  var KEY = "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo";
  var $ = function (id) { return document.getElementById(id); };
  var mp = $("mp"), box = $("mpv"), rows = document.querySelectorAll(".ap-t"), cur = null;
  function countPlay(slug) {
    try { if (!slug || sessionStorage.getItem("olfp_" + slug)) return; sessionStorage.setItem("olfp_" + slug, "1"); } catch (e) {}
    try {
      fetch(FS + ":commit?key=" + KEY, { method: "POST", headers: { "Content-Type": "application/json" }, keepalive: true,
        body: JSON.stringify({ writes: [{ transform: { document: "projects/olificec-community/databases/(default)/documents/plays/" + slug,
          fieldTransforms: [{ fieldPath: "n", increment: { integerValue: "1" } }] } }] }) })["catch"](function () {});
    } catch (e) {}
  }
  function play(btn) {
    if (!btn || !mp) return;
    if (cur) cur.classList.remove("on");
    cur = btn; btn.classList.add("on");
    var k = btn.getAttribute("data-kind"), src = btn.getAttribute("data-src");
    box.innerHTML = "";
    if (k === "audio") {
      var au = document.createElement("audio"); au.controls = true; au.autoplay = true; au.src = src; au.preload = "none"; box.appendChild(au);
      try { au.play(); } catch (e) {}
    } else {
      var f = document.createElement("iframe");
      f.src = src; f.title = btn.getAttribute("aria-label") || "Official player";
      f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.setAttribute("allowfullscreen", "");
      f.referrerPolicy = "strict-origin-when-cross-origin"; box.appendChild(f);
    }
    var c = btn.getAttribute("data-c");
    $("mpc").innerHTML = c ? '<img alt="" width="40" height="40" src="' + c.replace("hqdefault", "mqdefault").replace(/"/g, "") + '">' : "";
    $("mpt").textContent = btn.getAttribute("data-t"); $("mpa").textContent = btn.getAttribute("data-a");
    $("mpl").href = "/song/" + btn.getAttribute("data-slug") + ".html";
    mp.hidden = false; document.body.classList.add("mpon");
    countPlay(btn.getAttribute("data-slug"));
  }
  for (var i = 0; i < rows.length; i++) rows[i].addEventListener("click", function () { play(this); });
  var big = document.querySelector(".ap-play");
  if (big) big.addEventListener("click", function () { play(cur || rows[0]); });
  if ($("mpx")) $("mpx").addEventListener("click", function () { box.innerHTML = ""; mp.hidden = true; document.body.classList.remove("mpon"); if (cur) cur.classList.remove("on"); });
  /* Follow: kept on this phone only (no account needed). */
  var fl = document.querySelector(".ap-fl");
  if (fl) {
    var key = "olf_follow_" + fl.getAttribute("data-slug"), on = false;
    try { on = localStorage.getItem(key) === "1"; } catch (e) {}
    var draw = function () { fl.setAttribute("aria-pressed", on ? "true" : "false"); fl.textContent = on ? "Following" : "Follow"; };
    draw();
    fl.addEventListener("click", function () { on = !on; try { on ? localStorage.setItem(key, "1") : localStorage.removeItem(key); } catch (e) {} draw(); });
  }
  function share(url, title, btn) {
    if (navigator.share) { navigator.share({ title: title, url: url })["catch"](function () {}); return; }
    var done = function () { var t = btn.textContent; btn.textContent = "Link copied"; setTimeout(function () { btn.textContent = t; }, 1500); };
    if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, function () { prompt("Copy this link", url); });
    else prompt("Copy this link", url);
  }
  var sh = document.querySelectorAll(".ap-sh,.ap-shs");
  for (var j = 0; j < sh.length; j++) sh[j].addEventListener("click", function () { share(this.getAttribute("data-url"), this.getAttribute("data-title"), this); });
  /* Close any open ⋮ menu when another opens or on outside tap. */
  document.addEventListener("click", function (e) {
    var ds = document.querySelectorAll("details.ap-m[open]");
    for (var k = 0; k < ds.length; k++) if (!ds[k].contains(e.target)) ds[k].removeAttribute("open");
  });
})();
