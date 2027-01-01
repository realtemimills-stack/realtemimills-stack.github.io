/* Olificec presenter pop-up: "Watch: What is Olificec?" card + video lightbox. ES5 only (old phones). */
(function (w, d) {
  if (!d.createElement || !d.addEventListener || !d.body && !d.documentElement) return;
  var path = w.location.pathname || "/";
  /* never inside frames, embeds, widgets, ads or private/admin pages */
  try { if (w.self !== w.top) return; } catch (e) { return; }
  if (/\/(embed|widget|admin|chat|profile|privacy)\.html$/.test(path) || /^\/(ads|go)\//.test(path)) return;
  if (d.getElementById("olfPres")) return;

  var KEY = "olfPresHideUntil", DAYS = 3;
  var BASE = "/presenter/";
  var V916 = BASE + "what-is-olificec-9x16.mp4", V169 = BASE + "what-is-olificec-16x9.mp4";
  var VTT = BASE + "what-is-olificec.vtt", FACE = BASE + "kofi-ade-face.jpg", POSTER = BASE + "kofi-ade-poster.jpg";

  function now() { return new Date().getTime(); }
  function hidden() {
    try { var t = parseInt(w.localStorage.getItem(KEY) || "0", 10); return t && t > now(); } catch (e) { return false; }
  }
  function hideFor3Days() {
    try { w.localStorage.setItem(KEY, String(now() + DAYS * 864e5)); } catch (e) {}
  }

  /* footer link to the About page (site-wide, no per-page edits) */
  function footLink() {
    var f = d.querySelector ? d.querySelector("footer.foot") : null;
    if (!f || f.querySelector("a[href='/about-olificec.html']")) return;
    var a = d.createElement("a"); a.href = "/about-olificec.html"; a.appendChild(d.createTextNode("What is Olificec?"));
    var first = f.getElementsByTagName("a")[1];
    if (first) f.insertBefore(a, first); else f.appendChild(a);
  }
  if (d.readyState === "loading") d.addEventListener("DOMContentLoaded", footLink, false); else footLink();

  if (path === "/about-olificec.html" || hidden()) return;

  var css = "" +
    "#olfPres{position:fixed;right:12px;bottom:76px;z-index:9998;width:250px;max-width:calc(100% - 24px);background:#0b0b0d;color:#fff;border:1px solid rgba(245,197,66,.6);border-radius:14px;box-shadow:0 8px 28px rgba(0,0,0,.45);font:600 14px/1.25 system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;overflow:hidden;opacity:0;-webkit-transform:translateY(16px);transform:translateY(16px);-webkit-transition:opacity .35s,-webkit-transform .35s;transition:opacity .35s,transform .35s}" +
    "#olfPres.in{opacity:1;-webkit-transform:none;transform:none}" +
    "#olfPres .op-main{display:-webkit-box;display:-webkit-flex;display:flex;-webkit-box-align:center;-webkit-align-items:center;align-items:center;width:100%;padding:10px;margin:0;background:none;border:0;color:inherit;font:inherit;text-align:left;cursor:pointer}" +
    "#olfPres .op-face{position:relative;-webkit-flex:0 0 58px;flex:0 0 58px;width:58px;height:58px;border-radius:50%;background:#222 center/cover no-repeat;border:2px solid #f5c542;margin-right:10px}" +
    "#olfPres .op-play{position:absolute;right:-4px;bottom:-4px;width:22px;height:22px;border-radius:50%;background:#f5c542;color:#0b0b0d;font-size:11px;line-height:22px;text-align:center}" +
    "#olfPres .op-t{display:block;color:#f5c542;font-size:15px}#olfPres .op-s{display:block;font-weight:500;font-size:12px;opacity:.8;margin-top:3px}" +
    "#olfPres .op-bar{display:-webkit-box;display:-webkit-flex;display:flex;-webkit-box-pack:justify;-webkit-justify-content:space-between;justify-content:space-between;-webkit-box-align:center;-webkit-align-items:center;align-items:center;padding:0 8px 8px 10px;font-size:10px;opacity:.95}" +
    "#olfPres .op-ai{opacity:.6;letter-spacing:.02em}" +
    "#olfPres .op-btns button,#olfPresBox .op-skip{background:none;border:1px solid rgba(255,255,255,.35);color:#fff;border-radius:999px;font:600 12px/1 system-ui,Arial,sans-serif;padding:7px 11px;margin-left:6px;cursor:pointer}" +
    "#olfPres .op-x{width:30px;height:30px;padding:0!important;font-size:15px!important}" +
    "#olfPresBox{position:fixed;left:0;top:0;right:0;bottom:0;z-index:9999;background:rgba(0,0,0,.88);display:-webkit-box;display:-webkit-flex;display:flex;-webkit-box-align:center;-webkit-align-items:center;align-items:center;-webkit-box-pack:center;-webkit-justify-content:center;justify-content:center;padding:54px 10px 20px}" +
    "#olfPresBox video{max-width:100%;max-height:100%;border-radius:10px;background:#000;border:1px solid rgba(245,197,66,.5)}" +
    "#olfPresBox .op-top{position:absolute;top:10px;right:10px;left:10px;display:-webkit-box;display:-webkit-flex;display:flex;-webkit-box-pack:end;-webkit-justify-content:flex-end;justify-content:flex-end;-webkit-box-align:center;-webkit-align-items:center;align-items:center}" +
    "#olfPresBox .op-lbl{margin-right:auto;color:#f5c542;font:600 13px system-ui,Arial,sans-serif}" +
    "#olfPresBox .op-skip{font-size:14px;padding:9px 14px;background:#f5c542;color:#0b0b0d;border-color:#f5c542}" +
    "#olfPresBox .op-close{font-size:16px;width:38px;height:38px;padding:0}" +
    "@media (min-width:900px){#olfPres{bottom:20px}}";

  function el(tag, cls, txt) { var e = d.createElement(tag); if (cls) e.className = cls; if (txt) e.appendChild(d.createTextNode(txt)); return e; }

  var card, box, vid;
  function closeCard() {
    hideFor3Days();
    if (card && card.parentNode) card.parentNode.removeChild(card);
  }
  function closeBox() {
    hideFor3Days();
    if (vid) { try { vid.pause(); } catch (e) {} }
    if (box && box.parentNode) box.parentNode.removeChild(box);
    box = vid = null;
    d.removeEventListener("keydown", onKey, false);
  }
  function onKey(e) { if ((e.keyCode || e.which) === 27) closeBox(); }

  function openBox() {
    closeCard();
    var tall = (w.innerHeight || 0) >= (w.innerWidth || 0);
    box = el("div"); box.id = "olfPresBox"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "What is Olificec? video");
    var top = el("div", "op-top");
    top.appendChild(el("span", "op-lbl", "What is Olificec? \u00b7 AI presenter"));
    var skip = el("button", "op-skip", "Skip \u203a"); skip.type = "button"; skip.onclick = closeBox;
    var x = el("button", "op-skip op-close", "\u2715"); x.type = "button"; x.setAttribute("aria-label", "Close video"); x.onclick = closeBox;
    x.style.marginLeft = "8px"; x.style.background = "none"; x.style.color = "#fff"; x.style.borderColor = "rgba(255,255,255,.5)";
    top.appendChild(skip); top.appendChild(x); box.appendChild(top);
    vid = d.createElement("video");
    vid.setAttribute("controls", ""); vid.setAttribute("playsinline", ""); vid.setAttribute("preload", "metadata");
    vid.setAttribute("poster", POSTER);
    var src = d.createElement("source"); src.src = tall ? V916 : V169; src.type = "video/mp4"; vid.appendChild(src);
    var tr = d.createElement("track"); tr.kind = "captions"; tr.src = VTT; tr.srclang = "en"; tr.label = "English"; vid.appendChild(tr);
    vid.addEventListener("ended", function () { hideFor3Days(); }, false);
    box.appendChild(vid);
    box.addEventListener("click", function (e) { if (e.target === box) closeBox(); }, false);
    d.body.appendChild(box);
    d.addEventListener("keydown", onKey, false);
    /* started by the user's tap, so playing with sound is allowed and expected */
    try { var p = vid.play(); if (p && p["catch"]) p["catch"](function () {}); } catch (e) {}
  }

  function show() {
    if (hidden() || d.getElementById("olfPres") || d.getElementById("olfPresBox")) return;
    var st = el("style"); st.appendChild(d.createTextNode(css)); (d.head || d.documentElement).appendChild(st);
    card = el("div"); card.id = "olfPres"; card.setAttribute("role", "complementary"); card.setAttribute("aria-label", "Olificec video");
    var main = el("button", "op-main"); main.type = "button";
    var face = el("span", "op-face"); face.style.backgroundImage = "url(" + FACE + ")";
    face.appendChild(el("span", "op-play", "\u25b6"));
    var txt = el("span");
    txt.appendChild(el("span", "op-t", "Watch: What is Olificec?"));
    txt.appendChild(el("span", "op-s", "A 1-minute tour with Kofi Ade"));
    main.appendChild(face); main.appendChild(txt); main.onclick = openBox;
    var bar = el("div", "op-bar");
    bar.appendChild(el("span", "op-ai", "AI presenter"));
    var btns = el("span", "op-btns");
    var skip = el("button", "", "Skip \u203a"); skip.type = "button"; skip.onclick = closeCard;
    var x = el("button", "op-x", "\u2715"); x.type = "button"; x.setAttribute("aria-label", "Close"); x.onclick = closeCard;
    btns.appendChild(skip); btns.appendChild(x); bar.appendChild(btns);
    card.appendChild(main); card.appendChild(bar);
    d.body.appendChild(card);
    setTimeout(function () { if (card) card.className = "in"; }, 30);
  }

  function later() { setTimeout(show, 4000); }
  if (d.readyState === "complete") later(); else w.addEventListener("load", later, false);
})(window, document);
