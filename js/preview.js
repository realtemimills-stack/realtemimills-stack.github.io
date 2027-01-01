/* Olificec song previews (ES5, no libraries). Deezer: the page stores only the track id; a fresh signed 30 s preview
   URL is asked for when someone presses play (Deezer JSONP from the visitor's own browser, then proxy.cors.dev, then
   the Deezer link). Apple Music: if a stored preview link has expired, ask the iTunes lookup for a fresh one. */
(function (w, d) {
  if (!d.querySelectorAll) return;
  var n = 0;
  function jsonp(url, cb, ms) {
    var name = "olfPv" + (++n) + "_" + new Date().getTime(), s = d.createElement("script"), done = false;
    var t = setTimeout(function () { if (!done) { done = true; cleanup(); cb(null); } }, ms || 6000);
    function cleanup() { try { delete w[name]; } catch (e) { w[name] = undefined; } if (s.parentNode) s.parentNode.removeChild(s); }
    w[name] = function (data) { if (done) return; done = true; clearTimeout(t); cleanup(); cb(data); };
    s.onerror = function () { if (done) return; done = true; clearTimeout(t); cleanup(); cb(null); };
    s.src = url + (url.indexOf("?") < 0 ? "?" : "&") + "callback=" + name;
    (d.head || d.documentElement).appendChild(s);
  }
  function xhr(url, cb) {
    try {
      var x = new XMLHttpRequest(); x.open("GET", url, true); x.timeout = 8000;
      x.onreadystatechange = function () { if (x.readyState === 4) { var j = null; try { j = JSON.parse(x.responseText); } catch (e) {} cb(x.status === 200 ? j : null); } };
      x.ontimeout = function () { cb(null); }; x.send();
    } catch (e) { cb(null); }
  }
  function playCount(slug) { if (w.OlfPlays && w.OlfPlays.count) { try { w.OlfPlays.count(slug); } catch (e) {} } }
  var dz = d.querySelectorAll(".pv-dz"), i;
  for (i = 0; i < dz.length; i++) (function (box) {
    var id = box.getAttribute("data-dz"), link = box.getAttribute("data-url"), btn = box.querySelector(".pv-b"), au = box.querySelector("audio");
    if (!btn || !au || !au.play) return;  /* very old browser: the Deezer link stays */
    function fail() { btn.innerHTML = "Open on Deezer"; btn.onclick = function () { w.location.href = link; }; }
    function start(u) { au.removeAttribute("hidden"); au.src = u; btn.style.display = "none"; try { var p = au.play(); if (p && p["catch"]) p["catch"](function () {}); } catch (e) {} }
    btn.onclick = function () {
      btn.disabled = true; btn.innerHTML = "Loading…";
      jsonp("https://api.deezer.com/track/" + id + "?output=jsonp", function (j) {
        if (j && j.preview) { start(j.preview); return; }
        xhr("https://proxy.cors.dev/?url=" + encodeURIComponent("https://api.deezer.com/track/" + id), function (k) {
          btn.disabled = false;
          if (k && k.preview) start(k.preview); else fail();
        });
      });
    };
  })(dz[i]);
  var it = d.querySelectorAll(".pv-it"), j;
  for (j = 0; j < it.length; j++) (function (box) {
    var au = box.querySelector("audio"), id = box.getAttribute("data-it"), tried = false;
    if (!au || !au.addEventListener) return;
    au.addEventListener("error", function () {
      if (tried) return; tried = true;
      jsonp("https://itunes.apple.com/lookup?id=" + id + "&entity=song", function (r) {
        var t = r && r.results && r.results[0];
        if (t && t.previewUrl) { au.src = t.previewUrl; try { au.play(); } catch (e) {} }
      });
    }, true);
  })(it[j]);
})(window, document);
