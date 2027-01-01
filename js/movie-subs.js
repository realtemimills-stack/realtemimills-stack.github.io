/* Olificec Movies: "Watch with subtitles" player for free-licence films that ship subtitle files on archive.org.
   Plays the film's own archive.org file in a <video>, shows the subtitle file as captions, and can translate each
   caption into the visitor's language (free MyMemory translation API, a few lines at a time, cached on this device).
   ES5 only: XMLHttpRequest, no fetch/Promises. Without JavaScript the section is a plain list of links. */
(function (w, d) {
  var box = d.getElementById && d.getElementById("mvsub");
  if (!box || !w.XMLHttpRequest || !d.createElement("video").canPlayType) return;
  var video = box.getAttribute("data-video"), subs = [];
  try { subs = JSON.parse(box.getAttribute("data-subs") || "[]"); } catch (e) { return; }
  if (!subs.length) return;
  var LS = null; try { LS = w.localStorage; } catch (e) {}
  var TL = [["", "No translation"], ["yo", "Yorùbá"], ["ig", "Igbo"], ["ha", "Hausa"], ["fr", "Français"], ["ar", "العربية"], ["sw", "Kiswahili"], ["pt", "Português"],
    ["es", "Español"], ["zh-CN", "中文"], ["hi", "हिन्दी"], ["de", "Deutsch"], ["it", "Italiano"], ["ru", "Русский"], ["tr", "Türkçe"], ["am", "አማርኛ"], ["zu", "isiZulu"], ["en", "English"]];
  var cues = [], tcache = {}, tlang = "", pending = {}, quota = false;
  function el(t, c, txt) { var e = d.createElement(t); if (c) e.className = c; if (txt) e.appendChild(d.createTextNode(txt)); return e; }
  function secs(t) { var p = t.replace(",", ".").split(":"); return p.length === 3 ? (+p[0]) * 3600 + (+p[1]) * 60 + parseFloat(p[2]) : (+p[0]) * 60 + parseFloat(p[1]); }
  function parse(txt) {
    var out = [], blocks = txt.replace(/\r/g, "").split(/\n\s*\n/), i, m, lines, j, tl;
    for (i = 0; i < blocks.length; i++) {
      lines = blocks[i].split("\n");
      for (j = 0; j < lines.length; j++) {
        m = /(\d{1,2}:)?(\d{1,2}):(\d{2}[.,]\d{1,3})\s*-->\s*(\d{1,2}:)?(\d{1,2}):(\d{2}[.,]\d{1,3})/.exec(lines[j]);
        if (m) {
          tl = lines.slice(j + 1).join("\n").replace(/<[^>]+>/g, "").replace(/\{[^}]*\}/g, "");
          if (tl) out.push({ a: secs((m[1] || "0:") + m[2] + ":" + m[3]), b: secs((m[4] || "0:") + m[5] + ":" + m[6]), t: tl });
          break;
        }
      }
    }
    return out;
  }
  function key(i) { return tlang + ":" + box.getAttribute("data-id") + ":" + subIdx + ":" + i; }
  function getT(i) {
    if (tcache[key(i)]) return tcache[key(i)];
    try { var v = LS && LS.getItem("olfst:" + key(i)); if (v) { tcache[key(i)] = v; return v; } } catch (e) {}
    return null;
  }
  function translateFrom(i) {
    if (!tlang || quota) return;
    var batch = [], n = 0, k;
    for (k = i; k < cues.length && batch.length < 6; k++) { if (!getT(k) && !pending[key(k)]) { batch.push(k); n += cues[k].t.length; if (n > 380) break; } }
    if (!batch.length) return;
    var text = [], q;
    for (k = 0; k < batch.length; k++) { pending[key(batch[k])] = 1; text.push(cues[batch[k]].t.replace(/\n/g, " ")); }
    q = "https://api.mymemory.translated.net/get?q=" + encodeURIComponent(text.join("\n||\n")) + "&langpair=" + encodeURIComponent((box.getAttribute("data-lang") || "en") + "|" + tlang);
    var x = new XMLHttpRequest(), lang = tlang;
    x.open("GET", q, true);
    x.onreadystatechange = function () {
      if (x.readyState !== 4) return;
      var r = null; try { r = JSON.parse(x.responseText); } catch (e) {}
      var out = r && r.responseData && r.responseData.translatedText;
      if (r && (r.responseStatus == 429 || /QUOTA|LIMIT/i.test(String(out)))) { quota = true; note.innerHTML = "Free translation limit reached for today on this device; showing the original subtitles."; return; }
      var parts = out ? String(out).split(/\s*\|\|\s*/) : [];
      for (k = 0; k < batch.length; k++) {
        delete pending[lang + ":" + box.getAttribute("data-id") + ":" + subIdx + ":" + batch[k]];
        if (parts.length === batch.length && lang === tlang && parts[k]) {
          tcache[key(batch[k])] = parts[k];
          try { LS && LS.setItem("olfst:" + key(batch[k]), parts[k]); } catch (e) {}
        }
      }
    };
    x.send();
  }
  var subIdx = -1, cap, vid, note, last = -1;
  function show() {
    if (!cues.length || !vid) { cap.innerHTML = ""; return; }
    var t = vid.currentTime, i, hit = -1;
    for (i = (last > 0 && cues[last] && cues[last].a <= t) ? last : 0; i < cues.length; i++) { if (cues[i].a <= t && t <= cues[i].b) { hit = i; break; } if (cues[i].a > t) break; }
    if (hit >= 0) { last = hit; translateFrom(hit); }
    else if (i < cues.length) translateFrom(i);
    var txt = hit < 0 ? "" : (tlang && getT(hit)) || cues[hit].t;
    cap.innerHTML = ""; if (txt) { var sp = el("span", "", ""); sp.appendChild(d.createTextNode(txt)); cap.appendChild(sp); }
  }
  function loadSub(i) {
    subIdx = i; cues = []; last = -1; cap.innerHTML = "";
    if (i < 0) return;
    note.innerHTML = "Loading subtitles…";
    var x = new XMLHttpRequest();
    x.open("GET", subs[i].u, true);
    x.onreadystatechange = function () {
      if (x.readyState !== 4) return;
      cues = x.status >= 200 && x.status < 400 ? parse(x.responseText || "") : [];
      note.innerHTML = cues.length ? cues.length + " subtitle lines loaded." : "These subtitles could not be loaded.";
    };
    x.send();
  }
  function start(e) {
    if (e && e.preventDefault) e.preventDefault();
    box.innerHTML = "";
    var wrap = el("div", "mvsv"); vid = d.createElement("video");
    vid.controls = true; vid.preload = "metadata"; vid.src = video; vid.setAttribute("playsinline", "");
    cap = el("div", "mvcap"); cap.setAttribute("aria-live", "polite");
    wrap.appendChild(vid); wrap.appendChild(cap); box.appendChild(wrap);
    var row = el("div", "mvsr"), s1 = d.createElement("select"), s2 = d.createElement("select"), i, o;
    s1.setAttribute("aria-label", "Subtitles"); s2.setAttribute("aria-label", "Translate subtitles to");
    o = el("option", "", "Subtitles off"); o.value = "-1"; s1.appendChild(o);
    for (i = 0; i < subs.length; i++) { o = el("option", "", "Subtitles: " + subs[i].l); o.value = String(i); s1.appendChild(o); }
    for (i = 0; i < TL.length; i++) { o = el("option", "", (i ? "Translate to " : "") + TL[i][1]); o.value = TL[i][0]; s2.appendChild(o); }
    var saved = ""; try { saved = (LS && LS.getItem("olf_lang")) || ""; } catch (x) {}
    if (saved) { for (i = 0; i < TL.length; i++) if (TL[i][0] === saved) { s2.value = saved; tlang = saved; } }
    s1.onchange = function () { loadSub(parseInt(s1.value, 10)); };
    s2.onchange = function () { tlang = s2.value; quota = false; show(); };
    row.appendChild(s1); row.appendChild(s2); box.appendChild(row);
    note = el("p", "mvn", ""); box.appendChild(note);
    s1.value = "0"; loadSub(0);
    vid.addEventListener("timeupdate", show, false);
    try { vid.play(); } catch (x) {}
    return false;
  }
  var b = el("button", "btn", "▶ Watch with subtitles"); b.type = "button"; b.onclick = start;
  var lst = box.getElementsByTagName("ul")[0];
  box.insertBefore(b, lst || null);
})(window, document);
