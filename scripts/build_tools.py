#!/usr/bin/env python3
"""Olificec tool pages built with the site chrome: /lyrics-writer.html (artists write their OWN lyrics) and
/app.html (install Olificec as an app). Called by build_catalog.py."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
AI_URL = "https://ai.olificec.dpdns.org/"
APK_URL = "https://github.com/realtemimills-stack/realtemimills-stack.github.io/releases/latest"

LYCSS = """<style>.lw label{display:block;font-weight:600;font-size:14px;margin:10px 0 4px}.lw input,.lw select,.lw textarea{width:100%;box-sizing:border-box;border:1px solid #ccd0d5;border-radius:10px;padding:9px 10px;font-size:15px;background:#fff;color:#1c1e21}
.lw textarea{min-height:320px;font:15px/1.6 ui-monospace,Menlo,Consolas,monospace}.lw .row{display:flex;flex-wrap:wrap;gap:10px}.lw .row>div{flex:1 1 180px}.lwr{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.lwr span{display:inline-block;background:#f0f2f5;border-radius:999px;padding:5px 10px;font-size:14px;cursor:pointer}.lws{font-size:12.5px;color:#8a8d91}.lwp li{margin:4px 0}
body.dk .lw input,body.dk .lw select,body.dk .lw textarea{background:#17171b;color:#f1f1f1;border-color:#2c2c33}body.dk .lwr span{background:#26262d}</style>
"""

def lyrics_page(bc):
    main = f'''<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <span>Lyrics Writer</span></nav>
<section class="card pad lw"><h1>Lyrics Writer</h1>
<p class="mut">Write your own song, line by line. Pick a theme, language and mood, get a song plan with prompts, find rhymes, and count syllables so the lines sit on the beat. Your draft stays on this device.</p>
<form id="lwf" onsubmit="return false">
<div class="row"><div><label for="lwt">Theme or story</label><input id="lwt" placeholder="e.g. hustling from Ikorodu to the world"></div>
<div><label for="lwl">Language</label><select id="lwl"><option>English</option><option>Nigerian Pidgin</option><option>Yoruba</option><option>Igbo</option><option>Hausa</option><option>Yoruba + English</option><option>Pidgin + English</option><option>French</option><option>Swahili</option><option>Twi</option><option>Portuguese</option><option>Spanish</option></select></div></div>
<div class="row"><div><label for="lwm">Mood</label><select id="lwm"><option>Joyful</option><option>Peaceful</option><option>Love</option><option>Heartbreak</option><option>Hustle &amp; motivation</option><option>Party</option><option>Gratitude / praise</option><option>Street story</option></select></div>
<div><label for="lws">Song shape</label><select id="lws"><option value="v-c-v-c-b-c">Verse, Chorus, Verse, Chorus, Bridge, Chorus</option><option value="i-c-v-c-v-c-o">Intro, Chorus, Verse, Chorus, Verse, Chorus, Outro</option><option value="h-v-h-v-h">Hook, Verse, Hook, Verse, Hook</option></select></div></div>
<p><button class="btn" type="button" id="lwgo">Make my song plan</button> <a class="btn g" href="{AI_URL}" rel="noopener" target="_blank">Ask Olificec AI (Temi only)</a></p>
</form>
<label for="lwd">Your lyrics <small class="lws" id="lwsv"></small></label>
<div class="lwr" id="lwsec" aria-label="Add a section"><span data-sec="Verse">+ Verse</span><span data-sec="Pre-Chorus">+ Pre-Chorus</span><span data-sec="Chorus">+ Chorus</span><span data-sec="Hook">+ Hook</span><span data-sec="Bridge">+ Bridge</span><span data-sec="Outro">+ Outro</span></div><textarea id="lwd" spellcheck="true" placeholder="Your song plan appears here. Replace each prompt with your own words."></textarea>
<p class="lws" id="lwc" aria-live="polite"></p>
<p><button class="btn g" type="button" id="lwsave">⬇ Save as .txt</button> <button class="btn g" type="button" id="lwclr">Clear</button></p>
<h2>Rhyme helper</h2>
<div class="row"><div><label for="lwrw">Word to rhyme (English)</label><input id="lwrw" placeholder="e.g. money"></div></div>
<p><button class="btn g" type="button" id="lwrg">Find rhymes</button> <button class="btn g" type="button" id="lwlast">Rhyme my last line</button></p>
<p class="lws" style="margin:6px 0 0">Perfect rhymes</p><div class="lwr" id="lwrr"></div><p class="lws" style="margin:6px 0 0">Near / slant rhymes</p><div class="lwr" id="lwrn"></div>
<p class="lws">Tap a word to add it to your lyrics. Rhymes come from the free Datamuse word service (English). For Yoruba, Igbo, Hausa and Pidgin, the song plan gives sound-alike tips instead.</p>
<h2>Tips</h2><ul class="lwp"><li>Keep the chorus short and easy to sing back: 2 to 4 lines, one hook phrase.</li><li>Match syllables across paired lines so they ride the same beat.</li><li>Write from your own life: places, names and details only you know.</li><li>Only use your own words. Olificec does not publish other artists' lyrics, and copying them into your song isn't allowed.</li></ul>
</section>'''
    return bc.page("Lyrics Writer: write your own song lyrics free | Olificec", "Free lyrics writing tool for artists: song plans by theme, language and mood, a rhyme finder and a syllable counter. Write your own lyrics in English, Pidgin, Yoruba, Igbo, Hausa and more.",
                   "/lyrics-writer.html", "/lyrics-writer.html", main, bc.CSP, extra=LYCSS, js='<script src="/js/lyrics.js?v=2" defer></script>\n')

APCSS = """<style>.ap h2{margin-top:18px}.ap ol li{margin:6px 0;line-height:1.5}.ap .big{font-size:17px;padding:12px 18px}.ap .ok{display:none;color:#1b5e20;font-weight:700}.ap .dv{border:1px solid rgba(128,128,128,.25);border-radius:12px;padding:12px 14px;margin:10px 0}</style>
"""

def app_page(bc):
    main = f'''<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <span>Get the app</span></nav>
<section class="card pad ap"><h1>Get the Olificec app</h1>
<p class="mut">Olificec installs like an app on phones, tablets and computers: its own icon, full screen, and recently opened pages and search still work when your data is off. It's free and takes a few seconds.</p>
<p><button class="btn big" type="button" data-olf-install style="display:none" id="apinst">⬇ Install Olificec now</button>
<span class="ok" id="apdone">Installed. Look for the Olificec icon.</span></p>
<p class="mut small" id="apnone">If you don't see an Install button above, use the steps for your device below.</p>
<div class="dv" id="ios"><h2>iPhone and iPad</h2><ol><li>Open <b>olificec.dpdns.org</b> in <b>Safari</b>.</li><li>Tap <b>Share</b> (the square with an arrow). On newer iPhones with the compact tab bar, tap <b>⋯</b> first, then <b>Share</b>.</li><li>Scroll and tap <b>Add to Home Screen</b> (if it's missing, tap <b>Edit Actions</b> to add it). Keep <b>Open as Web App</b> on, then tap <b>Add</b>.</li></ol><p class="mut small">On iOS 16.4 and newer, Chrome and Edge also offer Add to Home Screen from their Share menu.</p></div>
<div class="dv" id="android"><h2>Android</h2><ol><li>Open the site in <b>Chrome</b> (or Edge, Samsung Internet, Opera).</li><li>Tap <b>Install app</b> when it appears, or open the <b>⋮</b> menu and tap <b>Install app</b> / <b>Add to Home screen</b>.</li><li>Tap <b>Install</b>.</li></ol>
<p>Prefer a file? <a href="{APK_URL}" rel="noopener">Download the Olificec APK</a> (free, from our GitHub Releases page). Allow "install unknown apps" for your browser when Android asks.</p></div>
<div class="dv" id="desktop"><h2>Windows, Mac and Linux</h2><ol><li>Open the site in <b>Chrome</b> or <b>Microsoft Edge</b>.</li><li>Click the <b>install icon</b> at the right end of the address bar (a screen with a down arrow), or open the menu and choose <b>Install Olificec</b> (Edge: <b>Apps › Install this site as an app</b>).</li><li>Click <b>Install</b>. Olificec opens in its own window and can be pinned to the taskbar or Dock.</li></ol><p class="mut small">Safari on Mac (Sonoma or newer): <b>File › Add to Dock</b>.</p></div>
<div class="dv" id="chromeos"><h2>Chromebook (ChromeOS)</h2><ol><li>Open the site in Chrome.</li><li>Click the install icon in the address bar, or <b>⋮ › Cast, save and share › Install page as app</b>.</li><li>Click <b>Install</b>. Olificec appears in your launcher.</li></ol></div>
<p class="mut small">The app is the same free Olificec site: no account needed, and it updates itself. It never stores songs or films from other sites on your device.</p>
</section>
<script src="/js/app-page.js?v=1" defer></script>'''
    return bc.page("Get the Olificec app: install free on phone or computer | Olificec", "Install Olificec as an app on iPhone, iPad, Android, Windows, Mac, Linux and Chromebook. Free, works offline for recently viewed pages.",
                   "/app.html", "/app.html", main, bc.CSP, extra=APCSS)

def build(bc):
    for name, fn in (("lyrics-writer.html", lyrics_page), ("app.html", app_page)):
        h = fn(bc); fp = P(name)
        if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != h: open(fp, "w", encoding="utf-8").write(h)
