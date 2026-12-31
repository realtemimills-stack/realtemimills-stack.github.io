/* Olificec compat: tiny ES5 polyfills so the site's scripts also run on old phones
   (Android 4.x, old iPhone Safari, UC Browser, old Samsung Internet). Loaded first, before every other script.
   Pages never depend on these: songs, links and players all work as plain HTML. */
(function (w, d) {
  var D = d.documentElement;
  D.className = D.className.replace(/\bno-js\b/, "") + " js";
  var EP = w.Element && Element.prototype;
  if (w.NodeList && !NodeList.prototype.forEach) NodeList.prototype.forEach = Array.prototype.forEach;
  if (EP && !EP.matches) EP.matches = EP.msMatchesSelector || EP.webkitMatchesSelector || function (s) {
    var m = (this.document || this.ownerDocument).querySelectorAll(s), i = m.length; while (--i >= 0 && m[i] !== this) {} return i > -1; };
  if (EP && !EP.closest) EP.closest = function (s) { var el = this; while (el && el.nodeType === 1) { if (el.matches(s)) return el; el = el.parentNode; } return null; };
  if (EP && !EP.remove) EP.remove = function () { if (this.parentNode) this.parentNode.removeChild(this); };
  if (!String.prototype.trim) String.prototype.trim = function () { return this.replace(/^\s+|\s+$/g, ""); };
  if (!Array.isArray) Array.isArray = function (a) { return Object.prototype.toString.call(a) === "[object Array]"; };
  if (!Date.now) Date.now = function () { return new Date().getTime(); };
  if (!w.requestAnimationFrame) w.requestAnimationFrame = function (f) { return setTimeout(function () { f(Date.now()); }, 16); };
  /* Minimal Promise (then/catch/resolve/reject/all) for browsers without one */
  if (!w.Promise) {
    var P = function (fn) {
      var st = 0, val, q = [], self = this;
      function settle(s, v) { if (st) return; if (s === 1 && v && typeof v.then === "function") { v.then(function (x) { settle(1, x); }, function (e) { settle(2, e); }); return; }
        st = s; val = v; setTimeout(function () { for (var i = 0; i < q.length; i++) run(q[i]); q = []; }, 0); }
      function run(h) { var cb = st === 1 ? h.f : h.r; if (typeof cb !== "function") { (st === 1 ? h.ok : h.no)(val); return; }
        try { h.ok(cb(val)); } catch (e) { h.no(e); } }
      self.then = function (f, r) { return new P(function (ok, no) { var h = { f: f, r: r, ok: ok, no: no }; if (st) setTimeout(function () { run(h); }, 0); else q.push(h); }); };
      self["catch"] = function (r) { return self.then(null, r); };
      try { fn(function (v) { settle(1, v); }, function (e) { settle(2, e); }); } catch (e) { settle(2, e); }
    };
    P.resolve = function (v) { return new P(function (ok) { ok(v); }); };
    P.reject = function (e) { return new P(function (ok, no) { no(e); }); };
    P.all = function (a) { return new P(function (ok, no) { var out = [], n = a.length; if (!n) ok(out);
      for (var i = 0; i < a.length; i++) (function (i) { P.resolve(a[i]).then(function (v) { out[i] = v; if (--n === 0) ok(out); }, no); })(i); }); };
    w.Promise = P;
  }
  /* Minimal fetch over XMLHttpRequest (GET/POST, text/json) */
  if (!w.fetch && w.XMLHttpRequest) {
    w.fetch = function (url, o) {
      o = o || {};
      return new Promise(function (ok, no) {
        var x = new XMLHttpRequest();
        x.open(o.method || "GET", url, true);
        var h = o.headers || {}; for (var k in h) if (h.hasOwnProperty(k)) x.setRequestHeader(k, h[k]);
        x.onload = function () { var t = x.responseText; ok({ ok: x.status >= 200 && x.status < 300, status: x.status,
          text: function () { return Promise.resolve(t); }, json: function () { return new Promise(function (a, b) { try { a(JSON.parse(t)); } catch (e) { b(e); } }); } }); };
        x.onerror = function () { no(new TypeError("Network request failed")); };
        x.send(o.body || null);
      });
    };
  }
})(window, document);
