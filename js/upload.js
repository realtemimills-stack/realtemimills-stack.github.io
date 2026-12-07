/* Olificec free song upload: paste link -> auto-fill from the platform, cover resized on the phone, saved to the review queue. No tokens, ever. */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var form = $("up"), msg = $("uMsg"), cover = "", coverFromLink = "", lastLink = "";
  function say(t, ok) { msg.hidden = false; msg.className = "msg " + (ok ? "ok" : "err"); msg.textContent = t; }
  function preview(src, note) { $("uPrev").hidden = !src; if (src) { $("uPrevImg").src = src; $("uPrevTx").textContent = note || ""; } }
  function detect() {
    var link = $("uLink").value.trim(); if (link === lastLink) return; lastLink = link;
    var p = OLF.parseLink(link), d = $("uDetect");
    if (!link) { d.textContent = ""; return; }
    if (!p) { d.textContent = "We could not read that link. Use an Audiomack, SoundCloud, YouTube, Spotify, Google Drive or Archive.org link that starts with https://"; return; }
    d.textContent = "Found a " + OLF.NAMES[p.kind] + " link. Reading the details…";
    OLF.oembed(link).then(function (o) {
      if (o.title && !$("uTitle").value) $("uTitle").value = o.title;
      if (o.artist && !$("uArtist").value) $("uArtist").value = o.artist;
      if (o.thumb) { coverFromLink = o.thumb; if (!cover) preview(o.thumb, "Artwork from your " + OLF.NAMES[p.kind] + " link"); }
      d.textContent = OLF.NAMES[p.kind] + " link ✓" + (o.title ? " Details filled in, please check them." : "");
    })["catch"](function () { d.textContent = OLF.NAMES[p.kind] + " link ✓ Please type the artist and title."; });
  }
  $("uLink").addEventListener("change", detect);
  $("uLink").addEventListener("paste", function () { setTimeout(detect, 50); });
  $("uLink").addEventListener("blur", detect);
  $("uCover").addEventListener("change", function () {
    var f = this.files && this.files[0]; if (!f) return;
    if (!/^image\//.test(f.type)) { say("Please choose a picture file for the cover."); return; }
    var img = new Image(), url = URL.createObjectURL(f);
    img.onload = function () {
      var s = Math.min(img.width, img.height), c = document.createElement("canvas"), n = Math.min(500, s);
      c.width = c.height = n;
      c.getContext("2d").drawImage(img, (img.width - s) / 2, (img.height - s) / 2, s, s, 0, 0, n, n);
      var q = 0.82; cover = c.toDataURL("image/jpeg", q);
      while (cover.length > 240000 && q > 0.4) { q -= 0.1; cover = c.toDataURL("image/jpeg", q); }
      URL.revokeObjectURL(url); preview(cover, "Your cover");
    };
    img.onerror = function () { say("That picture could not be opened. Try a JPG or PNG."); };
    img.src = url;
  });
  form.addEventListener("submit", function (e) {
    e.preventDefault(); msg.hidden = true;
    if ($("uWeb").value) return;
    var link = $("uLink").value.trim(), p = OLF.parseLink(link);
    var artist = $("uArtist").value.trim(), title = $("uTitle").value.trim(), genre = $("uGenre").value, contact = $("uContact").value.trim();
    if (!p) return say("Please paste the official link to your song (Audiomack, SoundCloud, YouTube, Spotify, Google Drive or Archive.org).");
    if (!artist || !title) return say("Please add the artist name and song title.");
    if (!genre) return say("Please choose a genre.");
    if (!cover && !coverFromLink) return say("Please add your cover art. It is required.");
    if (!contact) return say("Please add your email or WhatsApp so we can reach you.");
    if (!$("uRights").checked) return say("Please confirm you own or control the rights to this song.");
    if (!$("uTerms").checked) return say("Please accept the upload terms.");
    var btn = $("uSend"); btn.disabled = true; btn.textContent = "Sending…";
    OLF.fsCreate("submissions", {
      artist: artist.slice(0, 80), title: title.slice(0, 120), genre: genre, link: link.slice(0, 500),
      cover: (cover || coverFromLink).slice(0, 250000), desc: $("uDesc").value.trim().slice(0, 600), contact: contact.slice(0, 120),
      allowDownload: !!$("uDl").checked && (p.kind === "drive" || p.kind === "audio"), rights: true, terms: true, status: "pending"
    }).then(function () {
      form.reset(); cover = coverFromLink = lastLink = ""; preview(""); $("uDetect").textContent = "";
      say("Thank you! Your song is in the review queue. Olificec checks every upload, usually within a day, and it then appears on the Artists page.", true);
    })["catch"](function () {
      say("Sorry, that did not send. Check your connection and try again, or email ogmakeway@gmail.com.");
    }).then(function () { btn.disabled = false; btn.textContent = "Send my song for review"; });
  });
  if (!$("uDl").checked) {}
})();
