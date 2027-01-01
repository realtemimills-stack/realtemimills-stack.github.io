/* Olificec Lyrics Writer: song plan, syllable counter, rhyme helper (Datamuse, English), draft kept on this device.
   ES5 only. No lyrics by other artists are stored or shown: prompts ask for the writer's own words. */
(function (w, d) {
  var $ = function (id) { return d.getElementById(id); };
  var ta = $("lwd");
  if (!ta) return;
  var LS = null; try { LS = w.localStorage; } catch (e) {}
  try { if (LS && LS.getItem("olf_lyrics")) ta.value = LS.getItem("olf_lyrics"); } catch (e) {}
  var MOOD = {
    "Joyful": ["a bright morning moment", "something that makes you dance", "a celebration with your people"],
    "Peaceful": ["a quiet place you go to breathe", "what calm feels like in your body", "a prayer or wish for someone"],
    "Love": ["the first time you noticed them", "a small habit of theirs you love", "a promise you want to make"],
    "Heartbreak": ["the last thing they said", "a place that reminds you of them", "what you would tell your past self"],
    "Hustle & motivation": ["where you started", "the people who doubted you", "the day you will arrive"],
    "Party": ["the moment the song drops", "the dance move everybody knows", "who is in the club with you"],
    "Gratitude / praise": ["what you are thankful for today", "a time you were carried through", "who you want to thank by name"],
    "Street story": ["the street you grew up on", "a character everyone knows", "a lesson the streets taught you"]
  };
  var TIPS = {
    "Yoruba": "Tip: rhyme on the last vowel and its tone (e.g. -ẹ, -ọ, -an); tone patterns carry the melody.",
    "Igbo": "Tip: end paired lines on the same vowel sound and tone; call-and-response lines work well for hooks.",
    "Hausa": "Tip: match the final vowel and syllable length; repeat a short hook word for the chorus.",
    "Nigerian Pidgin": "Tip: Pidgin rhymes on sound, not spelling: 'dey / pay / way', 'gbege / wahala' rhythms.",
    "Pidgin + English": "Tip: switch languages at the hook for contrast; keep the chorus in the language fans will sing.",
    "Yoruba + English": "Tip: switch languages at the hook for contrast; keep the chorus in the language fans will sing."
  };
  var NAMES = { v: "Verse", c: "Chorus", b: "Bridge", i: "Intro", o: "Outro", h: "Hook" };
  function plan() {
    var theme = $("lwt").value || "your story", lang = $("lwl").value, mood = $("lwm").value, shape = $("lws").value.split("-");
    var p = MOOD[mood] || MOOD["Joyful"], out = [], vn = 0, i, s;
    out.push("TITLE: (your title about " + theme + ")");
    out.push("Language: " + lang + " · Mood: " + mood);
    if (TIPS[lang]) out.push(TIPS[lang]);
    out.push("");
    for (i = 0; i < shape.length; i++) {
      s = shape[i];
      if (s === "v") { vn++; out.push("[" + NAMES.v + " " + vn + "]"); out.push("(line 1: set the scene: " + p[(vn - 1) % p.length] + ")"); out.push("(line 2: rhyme with line 1)"); out.push("(line 3: a detail only you know about " + theme + ")"); out.push("(line 4: lead into the chorus)"); }
      else if (s === "c" || s === "h") { out.push("[" + NAMES[s] + "]"); out.push("(hook phrase: 3-6 words about " + theme + ", easy to sing back)"); out.push("(answer the hook in your own words)"); out.push("(repeat the hook)"); }
      else if (s === "b") { out.push("[Bridge]"); out.push("(change the view: what happens next, or what you have learned)"); out.push("(build up back into the chorus)"); }
      else { out.push("[" + NAMES[s] + "]"); out.push("(short spoken or sung line: your name, your city, a shout-out)"); }
      out.push("");
    }
    ta.value = out.join("\n"); count(); save();
  }
  function syl(word) {
    word = word.toLowerCase().replace(/[^a-zàáèéìíòóùúẹọṣ]/g, "");
    if (!word) return 0;
    if (word.length <= 3) return 1;
    word = word.replace(/(?:[^laeiouy]es|ed|[^laeiouy]e)$/, "").replace(/^y/, "");
    var m = word.match(/[aeiouyàáèéìíòóùúẹọ]{1,2}/g);
    return m ? m.length : 1;
  }
  function count() {
    var lines = ta.value.split("\n"), out = [], i, n, words, j;
    for (i = 0; i < lines.length; i++) {
      if (!lines[i] || /^\s*[\[(]/.test(lines[i])) continue;
      words = lines[i].split(/\s+/); n = 0;
      for (j = 0; j < words.length; j++) n += syl(words[j]);
      out.push(n);
    }
    $("lwc").innerHTML = out.length ? "Syllables per written line: " + out.join(" · ") : "Start writing: syllables per line show here.";
  }
  var svT = 0;
  function save() { try { if (LS) { LS.setItem("olf_lyrics", ta.value); var sv = $("lwsv"); if (sv) { sv.innerHTML = "Saved on this device"; clearTimeout(svT); svT = setTimeout(function () { sv.innerHTML = ""; }, 1800); } } } catch (e) {} }
  function addSection(name) {
    var v = ta.value; ta.value = v + (v && !/\n\n$/.test(v) ? (/\n$/.test(v) ? "\n" : "\n\n") : "") + "[" + name + "]\n";
    count(); save(); try { ta.focus(); ta.selectionStart = ta.selectionEnd = ta.value.length; } catch (e) {}
  }
  var secs = $("lwsec");
  if (secs) secs.onclick = function (e) { var t = e.target || e.srcElement; if (t && t.getAttribute && t.getAttribute("data-sec")) addSection(t.getAttribute("data-sec")); };
  var lastBtn = $("lwlast");
  if (lastBtn) lastBtn.onclick = function () {
    var lines = ta.value.replace(/\s+$/, "").split("\n"), i, m;
    for (i = lines.length - 1; i >= 0; i--) { if (lines[i] && !/^\s*[\[(]/.test(lines[i])) { m = /([A-Za-z']+)[^A-Za-z']*$/.exec(lines[i]); if (m) { $("lwrw").value = m[1]; rhymes(); } return; } }
  };
  function rhymes() { look("rel_rhy", $("lwrr")); look("rel_nry", $("lwrn")); }
  function look(rel, box) {
    var wd = ($("lwrw").value || "").replace(/[^A-Za-z' -]/g, "").trim();
    if (!wd || !w.XMLHttpRequest || !box) return;
    box.innerHTML = "Looking…";
    var x = new XMLHttpRequest();
    x.open("GET", "https://api.datamuse.com/words?max=30&md=s&" + rel + "=" + encodeURIComponent(wd), true);
    x.onreadystatechange = function () {
      if (x.readyState !== 4) return;
      var r = []; try { r = JSON.parse(x.responseText); } catch (e) {}
      if (!r.length) { box.innerHTML = "No rhymes found. Try a near rhyme or another word."; return; }
      box.innerHTML = "";
      for (var i = 0; i < r.length; i++) { var s = d.createElement("span"); s.appendChild(d.createTextNode(r[i].word + (r[i].numSyllables ? " \u00B7" + r[i].numSyllables : ""))); s.onclick = (function (t) { return function () { ta.value += (ta.value && !/\s$/.test(ta.value) ? " " : "") + t; count(); save(); }; })(r[i].word); box.appendChild(s); }
    };
    x.send();
  }
  function download() {
    var txt = ta.value || "";
    try {
      var b = new Blob([txt], { type: "text/plain;charset=utf-8" }), a = d.createElement("a");
      a.href = (w.URL || w.webkitURL).createObjectURL(b); a.download = "my-lyrics.txt"; d.body.appendChild(a); a.click(); d.body.removeChild(a);
    } catch (e) { w.prompt("Copy your lyrics:", txt); }
  }
  $("lwgo").onclick = plan;
  $("lwrg").onclick = rhymes;
  $("lwsave").onclick = download;
  $("lwclr").onclick = function () { if (w.confirm("Clear your draft?")) { ta.value = ""; save(); count(); } };
  ta.onkeyup = function () { count(); save(); };
  count();
})(window, document);
