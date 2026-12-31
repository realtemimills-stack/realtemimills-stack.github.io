/* Olificec Domains: free artist addresses under olificec.dpdns.org. ES5, no libraries. */
(function () {
  var ZONE = "olificec.dpdns.org", SITE = "https://olificec.dpdns.org";
  var FS = "https://firestore.googleapis.com/v1/projects/olificec-community/databases/(default)/documents";
  var KEY = "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo"; /* public web key; Firestore rules protect the queue */
  var BAD = ["fuck", "shit", "bitch", "nigga", "nigger", "porn", "pussy", "dick", "cunt", "whore", "slut", "rape", "nazi", "asshole", "bastard", "ashawo", "olosho", "scam"];
  var DB = null, waiting = [], SUB = false, current = "";
  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function addr(n) { return SUB ? n + "." + ZONE : ZONE + "/@" + n; }
  function link(n) { return SUB ? "https://" + n + "." + ZONE + "/" : "/@" + n; }

  function load(cb) {
    if (DB) return cb(DB);
    waiting.push(cb); if (waiting.length > 1) return;
    var x = new XMLHttpRequest();
    x.open("GET", "/data/domains.json?t=" + Math.floor(new Date().getTime() / 300000), true);
    x.onreadystatechange = function () {
      if (x.readyState !== 4) return;
      try { DB = JSON.parse(x.responseText); } catch (e) { DB = { domains: {}, reserved: [] }; }
      SUB = !!DB.subdomains_live;
      if (SUB) $("mode").innerHTML = "Every artist on Olificec already has one. Your address works as <b>yourname." + ZONE + "</b> (and " + ZONE + "/@yourname).";
      var w = waiting; waiting = []; for (var i = 0; i < w.length; i++) w[i](DB);
    };
    x.send(null);
  }

  function clean(v) {
    v = String(v || "").toLowerCase().replace(/^\s+|\s+$/g, "");
    v = v.replace(/^https?:\/\//, "").replace(/^www\./, "");
    v = v.replace(/\.olificec\.dpdns\.org.*$/, "").replace(/^olificec\.dpdns\.org\/@?/, "").replace(/^@/, "");
    v = v.replace(/[\s_.]+/g, "-");
    return v;
  }
  function rule(n) {
    if (!n) return "Type a name first.";
    if (/[^a-z0-9-]/.test(n)) return "Use only letters a–z, numbers and hyphens.";
    if (n.length < 3) return "Too short: use at least 3 characters.";
    if (n.length > 30) return "Too long: use 30 characters or fewer.";
    if (n.charAt(0) === "-" || n.charAt(n.length - 1) === "-") return "It can't start or end with a hyphen.";
    if (/--/.test(n)) return "Use one hyphen at a time.";
    var flat = n.replace(/-/g, "");
    for (var i = 0; i < BAD.length; i++) if (flat.indexOf(BAD[i]) >= 0) return "That name isn't allowed on Olificec.";
    return "";
  }
  function inList(a, v) { for (var i = 0; a && i < a.length; i++) if (a[i] === v) return true; return false; }

  function check(raw) {
    var n = clean(raw), res = $("res"); current = "";
    $("claim").style.display = "none";
    if (!n) { res.innerHTML = ""; return; }
    var bad = rule(n);
    load(function (d) {
      var e = (d.domains || {})[n], h;
      if (e) {
        h = '<div class="card"><div class="row"><div class="dn">' + esc(addr(n)) + '<small>' + (e.artist ? "Taken by " + esc(e.artist) : "Already taken") + '</small></div><span class="tag no">Taken</span></div>' +
          '<p style="margin:12px 0 0"><a class="btn g" href="' + esc(link(n)) + '">Open it</a> <span style="color:#8f846a;font-size:14px">Try another name, e.g. ' + esc(n) + '-music or ' + esc(n) + 'official.</span></p></div>';
      } else if (inList(d.reserved, n)) {
        h = '<div class="card"><div class="row"><div class="dn">' + esc(addr(n)) + '<small>Kept for Olificec</small></div><span class="tag rs">Reserved</span></div></div>';
      } else if (bad) {
        h = '<div class="card"><div class="row"><div class="dn">' + esc(n) + '<small class="err">' + esc(bad) + '</small></div><span class="tag no">Not allowed</span></div></div>';
      } else {
        current = n;
        h = '<div class="card"><div class="row"><div class="dn">' + esc(n + "." + ZONE) + '<small>Also: ' + esc(ZONE + "/@" + n) + '</small></div><span class="tag ok">Available</span></div>' +
          '<div class="row" style="margin-top:12px"><div class="price"><s>₦0</s>Free</div><a class="btn" href="#claim" id="goClaim">Claim free</a></div></div>';
      }
      res.innerHTML = h;
      var g = $("goClaim");
      if (g) g.onclick = function (ev) { if (ev && ev.preventDefault) ev.preventDefault(); openClaim(); };
    });
  }
  function openClaim() {
    if (!current) return;
    $("cn").innerHTML = esc(current + "." + ZONE);
    $("claim").style.display = "block"; $("cMsg").style.display = "none";
    try { $("claim").scrollIntoView(); } catch (e) {}
    try { $("cArtist").focus(); } catch (e) {}
  }
  function say(t, ok) { var m = $("cMsg"); m.style.display = "block"; m.className = "msg " + (ok ? "good" : "bad"); m.innerHTML = esc(t); }
  function slug(s) { return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 90); }
  function fsStr(o) { var f = {}; for (var k in o) if (o.hasOwnProperty(k)) f[k] = typeof o[k] === "boolean" ? { booleanValue: o[k] } : { stringValue: String(o[k]) }; return { fields: f }; }

  $("sf").onsubmit = function (ev) {
    if (ev && ev.preventDefault) ev.preventDefault();
    var v = $("q").value; check(v);
    try { if (history.replaceState) history.replaceState(null, "", "/domains.html?q=" + encodeURIComponent(clean(v))); } catch (e) {}
    return false;
  };
  var t = null;
  $("q").onkeyup = function () { clearTimeout(t); t = setTimeout(function () { check($("q").value); }, 250); };

  $("cf").onsubmit = function (ev) {
    if (ev && ev.preventDefault) ev.preventDefault();
    if ($("cWeb").value) return false;
    var n = current, artist = $("cArtist").value.replace(/^\s+|\s+$/g, ""), email = $("cEmail").value.replace(/^\s+|\s+$/g, ""), to = $("cTo").value.replace(/^\s+|\s+$/g, "");
    if (!n || rule(n)) { say("Search for an available name first."); return false; }
    if (!artist) { say("Please add your artist name."); return false; }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { say("Please add a working email so we can tell you when it's live."); return false; }
    if (to && !/^https:\/\/[^\s"'<>]+$/.test(to)) { say("The link must start with https://"); return false; }
    if (!$("cOwn").checked) { say("Please tick the box to confirm this is your artist name."); return false; }
    if (!to) to = SITE + "/artist/" + slug(artist) + ".html";
    var btn = $("cSend"); btn.disabled = true; btn.innerHTML = "Sending…";
    /* Same review queue as song uploads (Firestore "submissions"); genre "domain-claim" marks it. */
    var data = { artist: artist.slice(0, 80), title: (n + "." + ZONE).slice(0, 120), genre: "domain-claim", link: to.slice(0, 500),
      cover: "data:image/gif;base64,R0lGODlhAQABAAAAACw=", desc: ("domain:" + n + " | target:" + to).slice(0, 600), contact: email.slice(0, 120),
      allowDownload: false, rights: true, terms: true, status: "pending" };
    var x = new XMLHttpRequest();
    x.open("POST", FS + "/submissions?key=" + KEY, true);
    x.setRequestHeader("Content-Type", "application/json");
    x.onreadystatechange = function () {
      if (x.readyState !== 4) return;
      btn.disabled = false; btn.innerHTML = "Claim free";
      if (x.status >= 200 && x.status < 300) {
        say("Done! " + n + "." + ZONE + " is in the review queue. Olificec checks every claim, usually within a day. Once approved it opens " + to + ".", true);
        $("cf").reset();
      } else say("Sorry, that did not send. Check your connection and try again, or email ogmakeway@gmail.com.");
    };
    x.send(JSON.stringify(fsStr(data)));
    return false;
  };

  var m = /[?&]q=([^&#]*)/.exec(location.search);
  if (m) { var q = decodeURIComponent(m[1].replace(/\+/g, " ")); $("q").value = clean(q); check(q); }
  load(function () {});
})();
