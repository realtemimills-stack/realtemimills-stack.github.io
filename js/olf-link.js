/* Olificec shared helpers: official-link parsing, embed URLs, oEmbed auto-fill, Firestore REST (no SDK). */
(function (w) {
  var PROJECT = "olificec-community", KEY = "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo";
  var FS = "https://firestore.googleapis.com/v1/projects/" + PROJECT + "/databases/(default)/documents";
  var NAMES = { youtube: "YouTube", spotify: "Spotify", audiomack: "Audiomack", soundcloud: "SoundCloud", drive: "Google Drive", archive: "Archive.org", audio: "Olificec" };

  function parseLink(u) {
    u = String(u || "").trim(); var m;
    if (u.indexOf("https://") !== 0) return null;
    if ((m = /(?:youtube\.com\/(?:watch\?(?:.*&)?v=|shorts\/|embed\/|live\/)|youtu\.be\/)([\w-]{11})/.exec(u))) return { kind: "youtube", src: m[1] };
    if ((m = /open\.spotify\.com\/(?:intl-\w+\/)?(track|album|playlist|episode)\/([A-Za-z0-9]{10,40})/.exec(u))) return { kind: "spotify", src: m[1] + "/" + m[2] };
    if ((m = /audiomack\.com\/(?:embed\/)?(?:song\/)?([\w.-]+)\/song\/([\w.-]+)/.exec(u) || /audiomack\.com\/embed\/song\/([\w.-]+)\/([\w.-]+)/.exec(u))) return { kind: "audiomack", src: m[1] + "/" + m[2] };
    if (/^https:\/\/(www\.|m\.|on\.)?soundcloud\.com\/[\w-]+\/[\w-]+/.test(u)) return { kind: "soundcloud", src: u.split("?")[0] };
    if ((m = /drive\.google\.com\/(?:file\/d\/|open\?id=|uc\?(?:.*&)?id=)([\w-]{20,80})/.exec(u))) return { kind: "drive", src: m[1] };
    if ((m = /^https:\/\/archive\.org\/(?:details|embed|download)\/([\w.-]+)(\/[^?#]*)?/.exec(u))) {
      var f = (m[2] || "").replace(/^\/|\/$/g, "");
      if (/\.mp3$/i.test(f)) return { kind: "audio", src: "https://archive.org/download/" + m[1] + "/" + f };
      return { kind: "archive", src: m[1] };
    }
    if (/^https:\/\/[^?#]+\.(mp3|m4a|ogg|wav)(\?.*)?$/i.test(u)) return { kind: "audio", src: u };
    return null;
  }
  function embedUrl(p) {
    var k = p.kind, s = p.src;
    if (k === "youtube") return "https://www.youtube-nocookie.com/embed/" + s + "?autoplay=1&rel=0&modestbranding=1";
    if (k === "spotify") return "https://open.spotify.com/embed/" + s;
    if (k === "audiomack") return "https://audiomack.com/embed/song/" + s;
    if (k === "soundcloud") return "https://w.soundcloud.com/player/?url=" + encodeURIComponent(s) + "&color=%23d71920&auto_play=true&visual=false";
    if (k === "drive") return "https://drive.google.com/file/d/" + s + "/preview";
    if (k === "archive") return "https://archive.org/embed/" + s;
    return s;
  }
  function openUrl(p, link) {
    var k = p.kind, s = p.src;
    if (k === "youtube") return "https://www.youtube.com/watch?v=" + s;
    if (k === "spotify") return "https://open.spotify.com/" + s;
    if (k === "audiomack") { var a = s.split("/"); return "https://audiomack.com/" + a[0] + "/song/" + a[1]; }
    if (k === "drive") return "https://drive.google.com/file/d/" + s + "/view";
    if (k === "archive") return "https://archive.org/details/" + s;
    return link || s;
  }
  function getJSON(url, opts) {
    return fetch(url, opts).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
  }
  /* Ask the platform itself (oEmbed) for title, artist and its official artwork. */
  function oembed(link) {
    var p = parseLink(link); if (!p) return Promise.reject(new Error("unsupported"));
    var u = openUrl(p, link), e = encodeURIComponent(u), api = {
      youtube: "https://www.youtube.com/oembed?format=json&url=" + e,
      spotify: "https://open.spotify.com/oembed?url=" + e,
      soundcloud: "https://soundcloud.com/oembed?format=json&url=" + e,
      audiomack: "https://creators.audiomack.com/oembed?format=json&url=" + e
    }[p.kind];
    if (!api) return Promise.resolve({ kind: p.kind, thumb: "", title: "", artist: "" });
    return getJSON(api).then(function (d) { return clean(p.kind, d); });
  }
  function clean(kind, d) {
    var t = String(d.title || ""), a = String(d.author_name || "");
    a = a.replace(/\s*(VEVO|- Topic|Official)\s*$/i, "").trim();
    var m = /^(.+?)\s+[-–—]\s+(.+)$/.exec(t);
    if (kind === "soundcloud" && / by /.test(t) && !m) { var b = t.split(/ by (?!.* by )/); t = b[0]; a = b[1] || a; }
    else if (m) { a = m[1]; t = m[2]; }
    t = t.replace(/\s*[\(\[](official[^\)\]]*|lyrics?[^\)\]]*|audio|visuali[sz]er|music video|video|hd|4k)[\)\]]/ig, "").replace(/\s{2,}/g, " ").trim();
    return { kind: kind, title: t, artist: a, thumb: /^https:\/\//.test(d.thumbnail_url || "") ? d.thumbnail_url : "" };
  }
  function slugify(s) {
    s = String(s || ""); if (s.normalize) s = s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "");
    return s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").replace(/-{2,}/g, "-").slice(0, 90).replace(/-+$/, "") || "song";
  }
  /* Firestore REST value helpers */
  function toFs(o) {
    var f = {};
    Object.keys(o).forEach(function (k) {
      var v = o[k];
      f[k] = typeof v === "boolean" ? { booleanValue: v } : typeof v === "number" ? { integerValue: String(v) } : { stringValue: String(v) };
    });
    return { fields: f };
  }
  function fromFs(doc) {
    var o = { _id: doc.name.split("/").pop(), _created: doc.createTime };
    var f = doc.fields || {};
    Object.keys(f).forEach(function (k) { var v = f[k]; o[k] = "stringValue" in v ? v.stringValue : "booleanValue" in v ? v.booleanValue : "integerValue" in v ? +v.integerValue : "timestampValue" in v ? v.timestampValue : null; });
    return o;
  }
  function fsGet(path) { return getJSON(FS + "/" + path + (path.indexOf("?") < 0 ? "?" : "&") + "key=" + KEY); }
  function fsCreate(coll, data) {
    return getJSON(FS + "/" + coll + "?key=" + KEY, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(toFs(data)) });
  }
  /* +1 play, once per song per visit (Firestore rules only allow +1). */
  function countPlay(slug) {
    try {
      if (!slug || sessionStorage.getItem("olfp_" + slug)) return;
      sessionStorage.setItem("olfp_" + slug, "1");
    } catch (e) {}
    var name = "projects/" + PROJECT + "/databases/(default)/documents/plays/" + slug;
    fetch(FS.replace(/\/documents$/, "/documents:commit") + "?key=" + KEY, {
      method: "POST", headers: { "Content-Type": "application/json" }, keepalive: true,
      body: JSON.stringify({ writes: [{ transform: { document: name, fieldTransforms: [{ fieldPath: "n", increment: { integerValue: "1" } }] } }] })
    }).catch(function () {});
  }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  w.OLF = { parseLink: parseLink, embedUrl: embedUrl, openUrl: openUrl, oembed: oembed, slugify: slugify, fsGet: fsGet, fsCreate: fsCreate, fromFs: fromFs, toFs: toFs, countPlay: countPlay, esc: esc, NAMES: NAMES, FS: FS, KEY: KEY };
})(window);
