/* Olificec on every page: language picker (whole-site translation) + "Install app" button.
   ES5 only (old phones): no let/const, arrow functions, fetch or Promises. Old browsers simply skip what they can't do.
   Translation uses the free Google Translate website element, loaded only after a visitor picks a language.
   The choice is remembered (cookie "googtrans" + localStorage "olf_lang") and applied on every page. */
(function (w, d) {
  if (!d.getElementById || !d.createElement) return;
  var LANGS = [["en", "English"], ["yo", "Yorùbá"], ["ig", "Igbo"], ["ha", "Hausa"], ["fr", "Français"], ["ar", "العربية"], ["sw", "Kiswahili"],
    ["pt", "Português"], ["es", "Español"], ["zh-CN", "中文"], ["hi", "हिन्दी"], ["ak", "Twi (Akan)"], ["ee", "Eʋegbe"], ["zu", "isiZulu"], ["xh", "isiXhosa"],
    ["am", "አማርኛ"], ["so", "Soomaali"], ["rw", "Kinyarwanda"], ["ln", "Lingála"], ["de", "Deutsch"], ["it", "Italiano"], ["ru", "Русский"],
    ["tr", "Türkçe"], ["ko", "한국어"], ["ja", "日本語"], ["id", "Bahasa Indonesia"], ["bn", "বাংলা"], ["ur", "اردو"], ["ta", "தமிழ்"]];
  var LS = null;
  try { LS = w.localStorage; } catch (e) { LS = null; }
  function getLang() {
    var m = /(?:^|;\s*)googtrans=\/[^\/]*\/([^;]+)/.exec(d.cookie || "");
    if (m) return decodeURIComponent(m[1]);
    try { return (LS && LS.getItem("olf_lang")) || "en"; } catch (e) { return "en"; }
  }
  function setCookie(v) {
    var exp = v ? "; expires=" + new Date(new Date().getTime() + 31536e6).toUTCString() : "; expires=Thu, 01 Jan 1970 00:00:00 GMT";
    var val = v ? "/en/" + v : "";
    d.cookie = "googtrans=" + val + exp + "; path=/";
    var host = w.location.hostname;
    if (host.indexOf(".") > 0) d.cookie = "googtrans=" + val + exp + "; path=/; domain=." + host.replace(/^www\./, "");
  }
  function setLang(v) {
    try { if (LS) { if (v === "en") LS.removeItem("olf_lang"); else LS.setItem("olf_lang", v); } } catch (e) {}
    setCookie(v === "en" ? "" : v);
    w.location.reload();
  }
  var gtLoaded = false;
  function loadGT() {
    if (gtLoaded) return; gtLoaded = true;
    var box = d.createElement("div"); box.id = "olf-gt"; box.style.display = "none"; d.body.appendChild(box);
    w.olfGTInit = function () {
      try {
        new w.google.translate.TranslateElement({ pageLanguage: "en", autoDisplay: false, includedLanguages: (function () { var a = [], i; for (i = 1; i < LANGS.length; i++) a.push(LANGS[i][0]); return a.join(","); })() }, "olf-gt");
      } catch (e) {}
    };
    var s = d.createElement("script"); s.src = "https://translate.google.com/translate_a/element.js?cb=olfGTInit"; s.async = true; d.body.appendChild(s);
  }
  function css() {
    if (d.getElementById("olf-x-css")) return;
    var st = d.createElement("style"); st.id = "olf-x-css";
    st.appendChild(d.createTextNode(
      ".olf-lg{display:inline-block;margin:0 4px;max-width:118px;height:32px;border-radius:8px;border:1px solid rgba(245,197,66,.5);background:#141418;color:#f5c542;font:600 13px system-ui,sans-serif;padding:0 4px}" +
      ".olf-ib{display:none;align-items:center;height:32px;margin:0 4px;padding:0 10px;border-radius:8px;border:0;background:#f5c542;color:#141414;font:700 13px system-ui,sans-serif;cursor:pointer;white-space:nowrap;text-decoration:none;line-height:32px}" +
      ".olf-ib.on{display:inline-block}.olf-fx{position:fixed;right:10px;bottom:74px;z-index:9998;display:block;background:#0b0b0d;border:1px solid rgba(245,197,66,.45);border-radius:12px;padding:5px;box-shadow:0 4px 14px rgba(0,0,0,.35)}" +
      ".goog-te-banner-frame,.skiptranslate>iframe,#goog-gt-tt,.goog-te-balloon-frame,.VIpgJd-ZVi9od-ORHb-OEVmcd,.VIpgJd-ZVi9od-aZ2wEe-wOHMyf{display:none!important}body{top:0!important}font[style]{background:none!important;box-shadow:none!important}" +
      "@media (max-width:480px){.olf-bb .olf-hm,.olf-bb .olf-mv{display:none}.olf-bb .olf-ib{margin-left:auto}.olf-bb .olf-ib.on+.olf-lg{margin-left:4px}.olf-bb .olf-lg{margin-left:auto;max-width:96px}" +
      ".olf-ib.on{font-size:0;padding:0 11px;min-width:36px;text-align:center}.olf-ib.on:before{content:\"\\2B07  App\";font-size:13px}}"));
    (d.head || d.body).appendChild(st);
  }
  function picker() {
    var sel = d.createElement("select"), cur = getLang(), i, o;
    sel.className = "olf-lg notranslate"; sel.setAttribute("aria-label", "Language / translate this site"); sel.setAttribute("translate", "no");
    for (i = 0; i < LANGS.length; i++) {
      o = d.createElement("option"); o.value = LANGS[i][0]; o.appendChild(d.createTextNode((i ? "" : "\uD83C\uDF10 ") + LANGS[i][1]));
      if (LANGS[i][0] === cur) o.selected = true;
      sel.appendChild(o);
    }
    sel.onchange = function () { setLang(sel.value); };
    return sel;
  }
  /* ---- install ---- */
  var deferred = null, buttons = [];
  var standalone = (w.matchMedia && w.matchMedia("(display-mode: standalone)").matches) || w.navigator.standalone === true;
  var ua = w.navigator.userAgent || "";
  var iosSafari = /iP(hone|ad|od)/.test(ua) || (/Macintosh/.test(ua) && "ontouchend" in d);
  iosSafari = iosSafari && !/CriOS|FxiOS|EdgiOS/.test(ua);
  function instButton() {
    var b = d.createElement("a"); b.className = "olf-ib notranslate"; b.href = "/app.html"; b.appendChild(d.createTextNode("\u2B07 Install app"));
    b.onclick = function (e) {
      if (!deferred) return true; /* no prompt: go to /app.html for the steps */
      if (e && e.preventDefault) e.preventDefault();
      deferred.prompt();
      try { deferred.userChoice.then(function () { deferred = null; showInst(false); }); } catch (x) {}
      return false;
    };
    buttons.push(b); return b;
  }
  function showInst(on) {
    var i, all = d.querySelectorAll ? d.querySelectorAll(".olf-ib,[data-olf-install]") : buttons;
    for (i = 0; i < all.length; i++) {
      if (all[i].className.indexOf("olf-ib") >= 0) all[i].className = "olf-ib notranslate" + (on ? " on" : "");
      else all[i].style.display = on ? "" : "none";
    }
  }
  if (w.addEventListener) {
    w.addEventListener("beforeinstallprompt", function (e) { if (e.preventDefault) e.preventDefault(); deferred = e; w.olfInstallPrompt = e; showInst(true); }, false);
    w.addEventListener("appinstalled", function () { deferred = null; showInst(false); }, false);
  }
  w.olfInstall = function () { if (deferred) { deferred.prompt(); return true; } return false; };
  function init() {
    css();
    var bar = d.querySelector ? d.querySelector(".olf-bb") : null, home = d.querySelector ? d.querySelector(".olf-bb .olf-hm") : null;
    var p = picker(), ib = instButton();
    if (bar && home) { bar.insertBefore(ib, home); bar.insertBefore(p, home); }
    else {
      var fx = d.createElement("div"); fx.className = "olf-fx notranslate"; fx.appendChild(p); fx.appendChild(ib); d.body.appendChild(fx);
    }
    if (deferred || (iosSafari && !standalone)) showInst(true);
    if (getLang() !== "en") loadGT();
    if ("serviceWorker" in w.navigator && w.location.protocol === "https:") { try { w.navigator.serviceWorker.register("/sw.js"); } catch (e) {} }
  }
  if (d.readyState !== "loading") init();
  else if (d.addEventListener) d.addEventListener("DOMContentLoaded", init, false);
  else if (w.attachEvent) w.attachEvent("onload", init);
})(window, document);
