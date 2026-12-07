/* /play.html?s=<id>: shows a just-approved song at once, before its permanent page is built (about 30 minutes). */
(function () {
  var box = document.getElementById("pp"), m = /[?&]s=([\w-]{1,120})/.exec(location.search);
  function fail(t) { box.innerHTML = '<h1>Song not found</h1><p class="mut">' + t + '</p><p><a class="btn" href="/artists.html">Browse all songs</a></p>'; }
  if (!m) return fail("This link is missing the song.");
  var id = m[1];
  fetch("/data/songs.json", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (d) {
    for (var i = 0; i < d.songs.length; i++) if (d.songs[i].slug === id || d.songs[i].fs_id === id) { location.replace("/song/" + d.songs[i].slug + ".html#play"); throw "moved"; }
  })["catch"](function (e) { if (e === "moved") throw e; }).then(function () {
    return OLF.fsGet("songs/" + id);
  }).then(function (doc) {
    var s = OLF.fromFs(doc), p = OLF.parseLink(s.link), e = OLF.esc;
    if (!p || s.status === "hidden") return fail("This song is not available.");
    document.title = s.artist + " – " + s.title + " | Olificec";
    var name = OLF.NAMES[p.kind], h = { spotify: 152, audiomack: 252, soundcloud: 166, drive: 120, archive: 140 }[p.kind] || 0;
    var img = s.cover ? '<img src="' + e(s.cover) + '" alt="' + e(s.title) + ' cover" width="300" height="300">' : '<span class="ph" style="width:300px;height:300px"><i>' + e(s.title) + "</i></span>";
    var player = p.kind === "audio" ? '<audio controls preload="none" src="' + e(p.src) + '"></audio>' :
      '<button type="button" class="fac' + (p.kind === "youtube" ? " v" : "") + '" data-embed="' + e(OLF.embedUrl(p)) + '" data-h="' + h + '" data-slug="' + e(id) + '" aria-label="Play ' + e(s.title) + '">' +
      (p.kind === "youtube" ? '<img src="https://i.ytimg.com/vi/' + e(p.src) + '/hqdefault.jpg" alt="" width="480" height="360">' : img) +
      '<span class="pl" aria-hidden="true"></span><span class="fl">Tap to play · official ' + name + " player</span></button>";
    box.innerHTML = "<h1>" + e(s.artist) + " – " + e(s.title) + '</h1><p class="meta">' + (s.promote ? '<span class="bdg">Promoted</span>' : "") + '<span class="bdg g">' + e(s.genre || "") + "</span></p>" +
      '<figure class="ofr"><figcaption class="ofr-h"><img src="/images/brand/olificec-signature-light-240.png" alt="Olificec Music Entertainment" width="120" height="36"><span class="ofr-p"><i></i>Playing on Olificec</span></figcaption>' +
      '<div class="ofr-b">' + player + '</div><div class="ofr-f"><a href="/">olificec.dpdns.org</a><span>Official ' + name + " player</span></div></figure>" +
      '<p class="desc">' + e(s.desc || "") + '</p><p><a class="btn g" href="' + e(OLF.openUrl(p, s.link)) + '" target="_blank" rel="noopener">Open on ' + name + "</a></p>" +
      '<p class="mut small">Rights issue? <a href="/dmca.html">Copyright &amp; takedown</a>.</p>';
    var b = box.querySelector(".fac");
    if (b) b.addEventListener("click", function () {
      var f = document.createElement("iframe"); f.src = b.getAttribute("data-embed"); f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
      f.style.height = (+b.getAttribute("data-h") || Math.round(b.clientWidth * 9 / 16)) + "px"; f.title = s.title;
      var w = b.parentNode; w.className += " ld"; f.onload = function () { w.className = "ofr-b"; };
      w.replaceChild(f, b); OLF.countPlay(id);
    });
  })["catch"](function (e) { if (e !== "moved") fail("This song may have been removed, or your connection dropped."); });
})();
