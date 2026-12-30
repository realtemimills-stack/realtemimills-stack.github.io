#!/usr/bin/env python3
"""Olificec music catalogue builder.

Merges data/catalog.json (hand-picked songs) with songs published from the private admin page
(Firestore collection "songs": approved artist uploads and curator picks) and builds:
  song/<artist>-<title>.html   one SEO page per song, official embedded player in an Olificec frame
  artists.html                 the catalogue: search, genre filter, trending, promoted, all songs
  data/songs.json              public list used by play.html and the search box
  images/og/<slug>.jpg         Olificec-branded share image per song
  images/covers/<slug>.jpg     cover art sent in by artists (no paid storage needed)
  music/artists/<slug>.mp3     only for artist uploads that allow free download (tagged with the Olificec signature)
  index.html                   the "Promoted on Olificec" block between <!--PROMO--> markers
  sitemap.xml                  via scripts/auto_update.py
Runs on GitHub Actions (free) and locally. Never copies audio the artist did not upload with download allowed.
"""
import json, os, re, html, hashlib, unicodedata, urllib.request, urllib.parse, base64, io, sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://olificec.dpdns.org"
HOST = "olificec.dpdns.org"
PROJECT = "olificec-community"
API_KEY = "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo"  # public web key, same as community.js; Firestore rules protect the data
FS = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents"
UA = {"User-Agent": "Mozilla/5.0 (compatible; OlificecBot/1.0; +https://olificec.dpdns.org)", "Referer": SITE + "/"}
V = "8"
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
GENRES = ["Afrobeats", "Afropop", "Amapiano", "Street-hop", "Hip-Hop", "R&B", "Pop", "Gospel", "Highlife", "Fuji", "Alté", "Dancehall", "Drill", "Other"]
P = lambda *a: os.path.join(ROOT, *a)
esc = lambda s: html.escape(str(s or ""), quote=True)
log = lambda *a: print(*a, file=sys.stderr)


# ---------------- helpers ----------------
def slugify(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return re.sub(r"-{2,}", "-", s)[:90].strip("-") or "song"

def get(url, timeout=25, data=None, headers=None):
    h = dict(UA); h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout) as r:
        return r.read()

def parse_link(u):
    """Official link -> (kind, src). Mirrors parseLink() in js/olf-link.js."""
    u = (u or "").strip()
    if not u.startswith("https://"):
        return None, None
    m = re.search(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([\w-]{11})", u)
    if m: return "youtube", m.group(1)
    m = re.search(r"open\.spotify\.com/(?:intl-\w+/)?(track|album|playlist|episode)/([A-Za-z0-9]{10,40})", u)
    if m: return "spotify", m.group(1) + "/" + m.group(2)
    m = re.search(r"audiomack\.com/(?:embed/)?(?:song/)?([\w.-]+)/song/([\w.-]+)", u) or re.search(r"audiomack\.com/embed/song/([\w.-]+)/([\w.-]+)", u)
    if m: return "audiomack", m.group(1) + "/" + m.group(2)
    if re.match(r"https://(www\.|m\.|on\.)?soundcloud\.com/[\w-]+/[\w-]+", u):
        return "soundcloud", u.split("?")[0]
    m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:.*&)?id=)([\w-]{20,80})", u)
    if m: return "drive", m.group(1)
    m = re.match(r"https://archive\.org/(?:details|embed|download)/([\w.-]+)(/[^?#]*)?", u)
    if m:
        f = (m.group(2) or "").strip("/")
        if f.lower().endswith(".mp3"): return "audio", f"https://archive.org/download/{m.group(1)}/{f}"
        return "archive", m.group(1)
    if re.match(r"https://[^?#]+\.(mp3|m4a|ogg|wav)(\?.*)?$", u, re.I):
        return "audio", u
    return None, None

SRC_NAME = {"youtube": "YouTube", "spotify": "Spotify", "audiomack": "Audiomack", "soundcloud": "SoundCloud", "drive": "Google Drive", "archive": "Archive.org", "audio": "Olificec"}

def embed_url(kind, src):
    if kind == "youtube": return f"https://www.youtube-nocookie.com/embed/{src}?autoplay=1&rel=0&modestbranding=1"
    if kind == "spotify": return f"https://open.spotify.com/embed/{src}"
    if kind == "audiomack": return f"https://audiomack.com/embed/song/{src}"
    if kind == "soundcloud": return "https://w.soundcloud.com/player/?url=" + urllib.parse.quote(src, safe="") + "&color=%23d71920&auto_play=true&visual=false"
    if kind == "drive": return f"https://drive.google.com/file/d/{src}/preview"
    if kind == "archive": return f"https://archive.org/embed/{src}"
    return src

def open_url(s):
    k, src = s["kind"], s["src"]
    if k == "youtube": return f"https://www.youtube.com/watch?v={src}"
    if k == "spotify": return f"https://open.spotify.com/{src}"
    if k == "audiomack": a, b = src.split("/", 1); return f"https://audiomack.com/{a}/song/{b}"
    if k == "drive": return f"https://drive.google.com/file/d/{src}/view"
    if k == "archive": return f"https://archive.org/details/{src}"
    return s.get("link") or src

OEMBED = {"spotify": "https://open.spotify.com/oembed?url=", "soundcloud": "https://soundcloud.com/oembed?format=json&url=", "audiomack": "https://creators.audiomack.com/oembed?format=json&url="}
def official_thumb(s, cache):
    """Artwork the platform itself serves (YouTube thumbnail / oEmbed thumbnail_url), hotlinked, never re-hosted or edited."""
    if s["kind"] == "youtube": return f"https://i.ytimg.com/vi/{s['src']}/hqdefault.jpg"
    if s["kind"] not in OEMBED: return ""
    u = open_url(s)
    if u in cache: return cache[u]
    try:
        t = json.loads(get(OEMBED[s["kind"]] + urllib.parse.quote(u, safe=""), timeout=15)).get("thumbnail_url", "")
        t = t if t.startswith("https://") else ""
    except Exception as e:
        log("oembed", u, e); t = ""
    cache[u] = t
    return t

def dl_name(s):
    n = f'{s["artist"]} - {s["title"]} [{HOST}].mp3'
    return re.sub(r'[\\/:*?"<>|]+', "", n)


# ---------------- Firestore (REST, no SDK) ----------------
def fs_val(v):
    if "stringValue" in v: return v["stringValue"]
    if "booleanValue" in v: return v["booleanValue"]
    if "integerValue" in v: return int(v["integerValue"])
    if "doubleValue" in v: return v["doubleValue"]
    if "timestampValue" in v: return v["timestampValue"]
    if "nullValue" in v: return None
    if "mapValue" in v: return {k: fs_val(x) for k, x in v["mapValue"].get("fields", {}).items()}
    if "arrayValue" in v: return [fs_val(x) for x in v["arrayValue"].get("values", [])]
    return None

def fs_list(coll):
    out, tok = [], ""
    for _ in range(20):
        u = f"{FS}/{coll}?pageSize=300&key={API_KEY}" + (f"&pageToken={tok}" if tok else "")
        d = json.loads(get(u))
        for doc in d.get("documents", []):
            x = {k: fs_val(v) for k, v in doc.get("fields", {}).items()}
            x["_id"] = doc["name"].rsplit("/", 1)[1]; x["_created"] = doc.get("createTime", ""); x["_updated"] = doc.get("updateTime", "")
            out.append(x)
        tok = d.get("nextPageToken")
        if not tok: break
    return out


# ---------------- images & tags ----------------
def font(size, bold=True):
    from PIL import ImageFont
    for f in (["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else []) + ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        if os.path.exists(f): return ImageFont.truetype(f, size)
    try: return ImageFont.load_default(size)
    except Exception: return ImageFont.load_default()

def load_cover(s):
    """Cover image as PIL for covers we may use on our own images: Temi's and artist-sent covers only."""
    from PIL import Image
    c = s.get("cover_local")
    if c and os.path.exists(P(c.lstrip("/"))):
        return Image.open(P(c.lstrip("/"))).convert("RGB")
    return None

def wrap(draw, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= width: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines

def make_og(s):
    """1200x630 share image: cover (only when we own/were given it) + song + Olificec signature."""
    from PIL import Image, ImageDraw
    out = P("images", "og", s["slug"] + ".jpg")
    key = hashlib.sha1(json.dumps([s["artist"], s["title"], s.get("cover_local"), "og3"]).encode()).hexdigest()[:10]
    s["og"] = f"/images/og/{s['slug']}.jpg"
    stamp = P("images", "og", s["slug"] + ".key")
    if os.path.exists(out) and os.path.exists(stamp) and open(stamp).read() == key:
        return
    os.makedirs(P("images", "og"), exist_ok=True)
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), "#ffffff"); d = ImageDraw.Draw(im)
    cov = load_cover(s)
    if cov:
        w, h = cov.size; m = min(w, h)
        cov = cov.crop(((w - m) // 2, (h - m) // 2, (w - m) // 2 + m, (h - m) // 2 + m)).resize((H, H), Image.LANCZOS)
        im.paste(cov, (0, 0))
    else:
        d.rectangle([0, 0, H, H], fill="#141414")
        wm = Image.open(P("images/brand/olificec-watermark-transparent.png")).convert("RGBA").crop((40, 40, 1060, 322))
        wm = wm.resize((560, int(560 * wm.size[1] / wm.size[0])), Image.LANCZOS)
        im.paste(wm, ((H - wm.size[0]) // 2, (H - wm.size[1]) // 2), wm)
    d.rectangle([H, 0, W, 10], fill="#d71920")
    x, maxw = H + 40, W - H - 70
    y = 60
    d.text((x, y), "PLAYING ON OLIFICEC", font=font(24), fill="#d71920"); y += 52
    ft = font(54)
    for ln in wrap(d, s["title"], ft, maxw)[:3]:
        d.text((x, y), ln, font=ft, fill="#141414"); y += 64
    fa = font(34, bold=False)
    for ln in wrap(d, s["artist"], fa, maxw)[:2]:
        d.text((x, y + 6), ln, font=fa, fill="#4b4f56"); y += 44
    sig = Image.open(P("images/brand/olificec-signature-light.png")).convert("RGBA")
    sw = maxw; sig = sig.resize((sw, int(sw * sig.size[1] / sig.size[0])), Image.LANCZOS)
    im.paste(sig, (x - 10, H - sig.size[1] - 30), sig)
    im.save(out, "JPEG", quality=82, optimize=True, progressive=True)
    open(stamp, "w").write(key)

def branded_art(cover_path, size=600):
    """Cover with a small Olificec mark in the corner, for the MP3's embedded album art."""
    from PIL import Image, ImageDraw
    im = Image.open(cover_path).convert("RGB")
    w, h = im.size; m = min(w, h)
    im = im.crop(((w - m) // 2, (h - m) // 2, (w - m) // 2 + m, (h - m) // 2 + m)).resize((size, size), Image.LANCZOS)
    wm = Image.open(P("images/brand/olificec-watermark-transparent.png")).convert("RGBA").crop((40, 40, 1060, 322))
    ww = int(size * .28); wm = wm.resize((ww, int(ww * wm.size[1] / wm.size[0])), Image.LANCZOS)
    pad = int(size * .02)
    box = Image.new("RGBA", (wm.size[0] + 2 * pad, wm.size[1] + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(box).rounded_rectangle([0, 0, box.size[0] - 1, box.size[1] - 1], radius=pad * 2, fill=(15, 15, 15, 185))
    box.paste(wm, (pad, pad), wm)
    im.paste(box, (size - box.size[0] - pad * 2, size - box.size[1] - pad * 2), box)
    b = io.BytesIO(); im.save(b, "JPEG", quality=86); return b.getvalue()

def tag_mp3(path, s, cover_path):
    """Olificec signature in the file's tags only (no audio change, no voice tag)."""
    from mutagen.id3 import ID3, ID3NoHeaderError, COMM, WXXX, WPUB, APIC, TIT2, TPE1, TPUB
    url = f"{SITE}/song/{s['slug']}.html"
    try: t = ID3(path)
    except ID3NoHeaderError: t = ID3()
    want = f"olf-sig-3|{s['artist']}|{s['title']}|{hashlib.sha1(open(cover_path, "rb").read()).hexdigest()[:12] if cover_path else ''}"
    if any(f.desc == "olificec-sig" and f.text and f.text[0] == want for f in t.getall("COMM")):
        return False
    t.setall("COMM", [COMM(encoding=3, lang="eng", desc="", text=[HOST]), COMM(encoding=3, lang="eng", desc="olificec-sig", text=[want])])
    t.setall("WXXX", [WXXX(encoding=3, desc="Olificec", url=url)])
    t.setall("WPUB", [WPUB(url=SITE + "/")])
    if not t.getall("TIT2"): t.add(TIT2(encoding=3, text=[s["title"]]))
    if not t.getall("TPE1"): t.add(TPE1(encoding=3, text=[s["artist"]]))
    if s.get("origin") == "olificec": t.setall("TPUB", [TPUB(encoding=3, text=["Olificec Music Entertainment"])])
    if cover_path and os.path.exists(cover_path):
        # Olificec mark only on Olificec's own covers; other artists' artwork is embedded exactly as they sent it.
        art = branded_art(cover_path) if s.get("origin") == "olificec" else open(cover_path, "rb").read()
        t.setall("APIC", [APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=art)])
    t.save(path, v2_version=3)
    return True


# ---------------- catalogue ----------------
def normalize_fs(x):
    kind, src = parse_link(x.get("link", ""))
    if not kind or not str(x.get("artist", "")).strip() or not str(x.get("title", "")).strip():
        return None
    s = {"artist": x["artist"].strip()[:80], "title": x["title"].strip()[:120], "genre": (x.get("genre") or "Other")[:40],
         "region": (x.get("region") or "")[:20], "kind": kind, "src": src, "link": x.get("link", ""), "desc": (x.get("desc") or "")[:600],
         "origin": "artist" if x.get("origin") == "artist" else "curated", "promote": bool(x.get("promote")), "featured": False,
         "rank": 500, "fs_id": x["_id"], "updated": (x.get("_updated") or TODAY)[:10], "added": (x.get("_created") or TODAY)[:10],
         "allow_download": bool(x.get("allowDownload")) and x.get("origin") == "artist", "links": {}}
    s["slug"] = x["_id"] if re.fullmatch(r"[a-z0-9-]{3,120}", x["_id"]) else slugify(s["artist"] + "-" + s["title"])
    cov = x.get("cover") or ""
    if cov.startswith("data:image/") and s["origin"] == "artist":
        try:
            raw = base64.b64decode(cov.split(",", 1)[1])
            from PIL import Image
            im = Image.open(io.BytesIO(raw)).convert("RGB"); im.thumbnail((600, 600))
            os.makedirs(P("images", "covers"), exist_ok=True)
            im.save(P("images", "covers", s["slug"] + ".jpg"), "JPEG", quality=82, optimize=True)
            s["cover"] = s["cover_local"] = f"/images/covers/{s['slug']}.jpg"
        except Exception as e:
            log("cover", s["slug"], e)
    elif cov.startswith("https://") and s["origin"] == "artist":
        s["cover"] = cov[:500]
    if s["origin"] == "artist" and not s.get("cover"):
        log("artist upload without a cover, skipped:", s["slug"]); return None
    if s["origin"] == "curated":
        s["cover"] = official_thumb(s, OE_CACHE)
    if s["origin"] == "artist" and x.get("contactPublic"):
        pass  # artist contact details are never published
    for k in ("youtube", "spotify", "audiomack", "soundcloud"):
        if kind == k: s["links"][SRC_NAME[k]] = open_url(s)
    return s

def host_artist_download(s):
    """Artist ticked "allow free download": keep one tagged copy so the download carries the Olificec signature."""
    if not s.get("allow_download"): return
    rel = f"/music/artists/{s['slug']}.mp3"
    path = P(rel.lstrip("/"))
    if not os.path.exists(path):
        if s["kind"] == "drive": url = f"https://drive.google.com/uc?export=download&id={s['src']}"
        elif s["kind"] == "audio": url = s["src"]
        else: return
        try:
            data = get(url, timeout=60)
            if len(data) > 25 * 1024 * 1024 or not (data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
                log("download skipped (not an MP3 under 25 MB):", s["slug"]); return
            os.makedirs(os.path.dirname(path), exist_ok=True); open(path, "wb").write(data)
        except Exception as e:
            log("download fetch failed", s["slug"], e); return
    tag_mp3(path, s, P(s["cover_local"].lstrip("/")) if s.get("cover_local") else None)
    s["download"] = rel

OE_CACHE = {}
def load_all():
    base = json.load(open(P("data", "catalog.json"), encoding="utf-8"))["songs"]
    songs = []
    for b in base:
        s = dict(b); s["slug"] = slugify(s["artist"] + "-" + s["title"]); s.setdefault("updated", TODAY); s.setdefault("added", TODAY)
        if s.get("cover", "").startswith("/"): s["cover_local"] = s["cover"]
        songs.append(s)
    prev = {}
    try: prev = {x["slug"]: x for x in json.load(open(P("data", "songs.json"), encoding="utf-8"))["songs"]}
    except Exception: pass
    for x in prev.values():
        if x.get("oe"): OE_CACHE[x["oe"][0]] = x["oe"][1]
    for s in songs:  # keep first-seen dates stable
        if s["slug"] in prev: s["added"] = prev[s["slug"]].get("added", s["added"]); s["updated"] = prev[s["slug"]].get("updated", s["updated"])
    fs_ok = True
    try:
        live = [normalize_fs(x) for x in fs_list("songs") if x.get("status", "published") == "published"]
        live = [x for x in live if x]
    except Exception as e:
        fs_ok = False; log("Firestore songs not readable, keeping previous list:", e)
        live = [x for x in prev.values() if x.get("fs_id")]
    have = {s["slug"] for s in songs}
    for s in live:
        if s["slug"] in have: s["slug"] = s["slug"] + "-" + s["fs_id"][:5].lower()
        have.add(s["slug"]); songs.append(s)
    plays = {}
    try:
        for x in fs_list("plays"): plays[x["_id"]] = int(x.get("n") or 0)
    except Exception as e:
        log("plays not readable:", e)
        plays = {k: v.get("plays", 0) for k, v in prev.items()}
    for s in songs: s["plays"] = plays.get(s["slug"], 0)
    return songs, fs_ok


# ---------------- page chrome (taken from the built homepage so menus stay identical) ----------------
def chrome():
    h = open(P("index.html"), encoding="utf-8").read()
    cut = lambda a, b: h[h.index(a): h.index(b, h.index(a)) + len(b)]
    top = cut('<a class="skip"', "</header>")
    menu = cut('<nav class="left menu"', "</nav>")
    foot = cut('<footer class="foot">', "</footer>")
    tabs = cut('<nav class="tabs"', "</nav>")
    csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)"', h).group(1)
    return top, menu, foot, tabs, csp

def set_on(block, href):
    block = block.replace(' class=on', '').replace(' class="on"', '')
    block = re.sub(r'class="on ([^"]*)"', r'class="\1"', block)
    return block.replace(f'<a href="{href}">', f'<a href="{href}" class=on>', 1)

def head(title, desc, path, csp, og=None, ld=None, noindex=False, extra=""):
    url = SITE + path; og = og or SITE + "/images/og-olificec.jpg"
    t, d = esc(title), esc(desc)
    lds = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")}</script>\n' for x in (ld or []))
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{t}</title>
<meta name="description" content="{d}">
{'<meta name="robots" content="noindex,follow">' if noindex else f'<link rel="canonical" href="{url}">'}
<meta name="theme-color" content="#ffffff">
<link rel="icon" href="/icons/olificec-192.png">
<link rel="apple-touch-icon" href="/icons/olificec-192.png">
<link rel="manifest" href="/manifest.webmanifest">
<meta property="og:site_name" content="Olificec Music">
<meta property="og:locale" content="en_NG">
<meta property="og:type" content="{'music.song' if path.startswith('/song/') else 'website'}">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{og}">
<meta property="og:image:secure_url" content="{og}">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{t} – playing on Olificec, olificec.dpdns.org">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t}">
<meta name="twitter:description" content="{d}">
<meta name="twitter:image" content="{og}">
<link rel="stylesheet" href="/olf.css?v=6">
<link rel="stylesheet" href="/mp.css?v={V}">
{extra}{lds}</head>
'''

def page(title, desc, path, active, main, csp, aside="", og=None, ld=None, noindex=False, js="", extra=""):
    top, menu, foot, tabs, _ = CH
    shell = '<div class="shell">' if aside else '<div class="shell two">'
    return head(title, desc, path, csp, og, ld, noindex, extra) + f'''<body>
{set_on(top, active)}
{shell}
{set_on(menu, active)}
<main id="main">
{main}
</main>
{f'<aside class="right">{aside}</aside>' if aside else ''}
</div>
{foot}
{set_on(tabs, active)}
{js}<script src="/js/sw-reg.js?v={V}" defer></script>
</body>
</html>
'''

FREE_LINE = '<p class="free">Free promotion for every artist. Want more reach? <a href="/advertise.html">Advertise with us</a></p>'

def placeholder(s, size):
    return f'<span class="ph" style="width:{size}px;height:{size}px" role="img" aria-label="{esc(s["title"])}"><i>{esc(s["title"][:28])}</i></span>'

def thumb(s, size=64, lazy=True):
    c = s.get("cover")
    if not c: return placeholder(s, size)
    if s["kind"] == "youtube" and "i.ytimg.com" in c: c = c.replace("hqdefault", "mqdefault")
    if c == "/images/adunni-cover.jpg": c = "/images/adunni-128.jpg"
    if c == "/images/temi-mills-400.jpg": c = "/images/temi-mills-144.jpg"
    return f'<img src="{esc(c)}" alt="{esc(s["title"])} cover" width="{size}" height="{size}"{" loading=lazy" if lazy else ""} decoding="async">'

def badge(s):
    b = ""
    if s.get("origin") == "olificec": b += '<span class="bdg o">Olificec</span>'
    if s.get("promote"): b += '<span class="bdg">Promoted</span>'
    if s.get("download"): b += '<span class="bdg d">Free download</span>'
    return b

def badge1(s):
    if s.get("download"): return '<span class="bdg d">Free download</span>'
    if s.get("origin") == "olificec": return '<span class="bdg o">Olificec</span>'
    if s.get("promote"): return '<span class="bdg">Promoted</span>'
    return ""

def card(s, lazy=True):
    q = esc((s["artist"] + " " + s["title"] + " " + s["genre"]).lower())
    return (f'<a class="sc" href="/song/{s["slug"]}.html#play" aria-label="Play {esc(s["title"])} by {esc(s["artist"])}" data-g="{esc(s["genre"])}" data-r="{esc(s.get("region", ""))}" data-q="{q}">'
            f'<span class="cv">{thumb(s, 64, lazy)}</span><span class="tx"><b>{esc(s["title"])}</b><small>{esc(s["artist"])} · {esc(s["genre"])}</small><span>{badge1(s)}</span></span>'
            f'<span class="tp" aria-hidden="true">▶ Tap to play</span></a>')

def player(s, eager=True):
    """Official player, unchanged, inside an Olificec-branded frame. Loads on tap so pages stay light on cheap phones."""
    k = s["kind"]
    src_name = SRC_NAME.get(k, "")
    if k == "audio":
        dl = s.get("download") and s["src"] == s["download"]
        body = f'<audio controls preload="none" src="{esc(s["src"])}" data-slug="{s["slug"]}" aria-label="Play {esc(s["title"])}"></audio>'
        if s.get("cover_local"):
            body = f'<img class="pcov" src="{esc(s["cover_local"])}" alt="{esc(s["title"])} cover art" width="300" height="300"{"" if eager else " loading=lazy"} decoding="async">' + body
        who = "Hosted by Olificec with the artist's permission" if s.get("origin") != "olificec" else "Olificec Music Entertainment"
    else:
        img = ""
        if k == "youtube":
            img = f'<img src="https://i.ytimg.com/vi/{esc(s["src"])}/hqdefault.jpg" alt="{esc(s["artist"])} – {esc(s["title"])} official video" width="480" height="360"{"" if eager else " loading=lazy"} decoding="async">'
        elif s.get("cover"):
            img = f'<img src="{esc(s["cover"])}" alt="{esc(s["title"])} cover" width="300" height="300"{"" if eager else " loading=lazy"} decoding="async">'
        else:
            img = placeholder(s, 300)
        h = {"youtube": 0, "spotify": 152, "audiomack": 252, "soundcloud": 166, "drive": 120, "archive": 140}.get(k, 160)
        body = (f'<button type="button" class="fac{" v" if k == "youtube" else ""}" data-embed="{esc(embed_url(k, s["src"]))}" data-h="{h}" data-slug="{s["slug"]}" '
                f'aria-label="Play {esc(s["title"])} by {esc(s["artist"])} ({src_name} player)">{img}<span class="pl" aria-hidden="true"></span>'
                f'<span class="fl">Tap to play · official {src_name} player</span></button>'
                f'<noscript><a class="btn" href="{esc(open_url(s))}" rel="noopener">Play on {src_name}</a></noscript>')
        who = f"Official {src_name} player" + (f" · {esc(s['channel'])}" if s.get("channel") else "")
    return (f'<figure class="ofr"><figcaption class="ofr-h"><picture><source srcset="/images/brand/olificec-signature-light-240.webp" type="image/webp">'
            f'<img src="/images/brand/olificec-signature-light-240.png" alt="Olificec Music Entertainment" width="120" height="36"></picture>'
            f'<span class="ofr-p"><i aria-hidden="true"></i>Playing on Olificec</span></figcaption>'
            f'<div class="ofr-b">{body}</div>'
            f'<div class="ofr-f"><a href="/">{HOST}</a><span>{who}</span></div></figure>')

def share(s):
    url = f"{SITE}/song/{s['slug']}.html"
    txt = f"{s['artist']} – {s['title']} | Listen free on Olificec"
    u, t = urllib.parse.quote(url, safe=""), urllib.parse.quote(txt + " " + url, safe="")
    return (f'<div class="shr" data-url="{esc(url)}" data-title="{esc(txt)}"><b>Share</b>'
            f'<a class="s-wa" href="https://wa.me/?text={t}" target="_blank" rel="noopener">WhatsApp</a>'
            f'<a href="https://twitter.com/intent/tweet?text={urllib.parse.quote(txt, safe="")}&amp;url={u}" target="_blank" rel="noopener">X</a>'
            f'<a href="https://t.me/share/url?url={u}&amp;text={urllib.parse.quote(txt, safe="")}" target="_blank" rel="noopener">Telegram</a>'
            f'<button type="button" class="cp">Copy link</button><button type="button" class="ns" hidden>More…</button></div>')


# ---------------- pages ----------------
def song_page(s, songs):
    path = f"/song/{s['slug']}.html"
    url = SITE + path
    title = f"{s['artist']} – {s['title']}"
    desc = (s.get("desc") or f"Listen to {s['title']} by {s['artist']} on Olificec.")
    meta_desc = f"{title}: play the official {SRC_NAME.get(s['kind'], '')} {'video' if s['kind'] == 'youtube' else 'track'} free on Olificec. {desc}"[:300]
    rec = {"@type": "MusicRecording", "@id": url + "#song", "name": s["title"], "url": url, "genre": s["genre"],
           "byArtist": {"@type": "MusicGroup", "name": s["artist"]}, "image": (SITE + s["cover"]) if s.get("cover", "").startswith("/") else s.get("cover") or SITE + s["og"],
           "description": desc, "inLanguage": "en", "isFamilyFriendly": True}
    if s["kind"] == "youtube":
        rec["subjectOf"] = {"@type": "VideoObject", "name": title, "embedUrl": f"https://www.youtube-nocookie.com/embed/{s['src']}", "url": open_url(s),
                            "thumbnailUrl": f"https://i.ytimg.com/vi/{s['src']}/hqdefault.jpg", "uploadDate": s.get("added", TODAY), "description": desc}
    elif s["kind"] != "audio":
        rec["sameAs"] = open_url(s)
    if s.get("download"):
        rec["audio"] = {"@type": "AudioObject", "contentUrl": SITE + s["download"], "encodingFormat": "audio/mpeg"}
    if s.get("origin") == "olificec":
        rec["byArtist"] = {"@type": "MusicGroup", "name": s["artist"], "@id": SITE + "/#temi"}; rec["recordLabel"] = {"@id": SITE + "/#org"}
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
              {"@type": "ListItem", "position": 2, "name": "Artists", "item": SITE + "/artists.html"}, {"@type": "ListItem", "position": 3, "name": title, "item": url}]}
    btns = ""
    if s.get("download"):
        btns += f'<a class="btn" href="{esc(s["download"])}" download="{esc(dl_name(s))}" data-dl="{s["slug"]}">⬇ Download MP3 (free)</a>'
    for name, l in (s.get("links") or {}).items():
        btns += f'<a class="btn g" href="{esc(l)}" target="_blank" rel="noopener">{esc(name)}</a>'
    if not s.get("links") and s["kind"] not in ("audio",):
        btns += f'<a class="btn g" href="{esc(open_url(s))}" target="_blank" rel="noopener">Open on {SRC_NAME[s["kind"]]}</a>'
    same = [x for x in songs if x["artist"] == s["artist"] and x["slug"] != s["slug"]][:4]
    more = [x for x in TRENDING if x["slug"] != s["slug"] and x not in same][:6]
    src_note = ("This song is hosted by Olificec Music Entertainment." if s.get("origin") == "olificec" else
                "Uploaded by the artist, who owns or controls the rights." if s.get("origin") == "artist" else
                f"Played from the rights holder's official {SRC_NAME[s['kind']]} page. Olificec does not host or copy this recording.")
    main = f'''<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/artists.html">Artists</a> › <span>{esc(s["artist"])}</span></nav>
<article class="card pad song-pg">
<h1>{esc(s["artist"])} – {esc(s["title"])}</h1>
<p class="meta">{badge(s)}<span class="bdg g">{esc(s["genre"])}</span>{f'<span class="bdg g">{esc(s.get("region"))}</span>' if s.get("region") else ""}</p>
{player(s)}
<p class="desc">{esc(desc)}</p>
<div class="acts2">{btns}</div>
{share(s)}
<p class="mut small">{src_note} Rights issue? <a href="/dmca.html">Copyright &amp; takedown</a>.</p>
</article>
{f'<section class="card pad"><h2>More from {esc(s["artist"])}</h2><div class="sl">{"".join(card(x) for x in same)}</div></section>' if same else ""}
<div class="card pad pa-slot" data-partner-ads data-placement="songs" hidden></div>
<section class="card pad"><h2>Trending on Olificec</h2><div class="sl">{"".join(card(x) for x in more)}</div><p><a class="btn g" href="/artists.html">All artists &amp; songs</a></p></section>
<section class="card pad cta"><h2>Are you an artist?</h2>{FREE_LINE}<a class="btn" href="/upload.html">Upload your song free</a></section>'''
    return page(f"{title} | Olificec", meta_desc, path, "/artists.html", main, CSP, og=SITE + s["og"], ld=[{"@context": "https://schema.org", "@graph": [rec, crumbs]}],
                js=f'<script src="/js/song.js?v={V}" defer></script>\n<script src="/js/partner-ads.js?v={V}" defer></script>\n')

def artists_page(songs):
    temi = [s for s in songs if s.get("featured")]
    promo = [s for s in songs if s.get("promote") and not s.get("featured")]
    allsongs = sorted(songs, key=lambda s: (s["artist"].lower(), s["title"].lower()))
    artists = sorted({s["artist"] for s in songs}, key=str.lower)
    genres = [g for g in GENRES if any(s["genre"] == g for s in songs)] + sorted({s["genre"] for s in songs} - set(GENRES))
    tl = "".join(f'<li><span class="n">{i + 1}</span>{card(s)}</li>' for i, s in enumerate(TRENDING[:10]))
    feat = "".join(f'''<div class="ft">{thumb(s, 72, lazy=False)}<div class="tx"><a href="/song/{s["slug"]}.html"><b>{esc(s["title"])}</b></a><small>{esc(s["artist"])} · {esc(s["genre"])}</small>
<audio controls preload="none" src="{esc(s["src"])}" data-slug="{s["slug"]}" aria-label="Play {esc(s["title"])}"></audio>
<a class="btn" href="{esc(s["download"])}" download="{esc(dl_name(s))}" data-dl="{s["slug"]}">⬇ Download MP3</a></div></div>''' for s in temi)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": SITE + "/artists.html", "url": SITE + "/artists.html", "name": "Artists & Songs on Olificec",
         "isPartOf": {"@id": SITE + "/#site"}, "about": "Free music promotion for independent and established artists"},
        {"@type": "ItemList", "name": "Trending on Olificec", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/song/{s['slug']}.html", "name": f"{s['artist']} – {s['title']}"} for i, s in enumerate(TRENDING[:10])]}]}
    main = f'''<section class="card pad"><h1>Artists &amp; Songs</h1>
<p class="mut" style="margin:0 0 6px">Play songs from every artist on Olificec, from Naija street-hop to US pop. Official players only; downloads only when the artist allows it.</p>
{FREE_LINE}
<form class="srch" role="search" id="asf"><label class="sr" for="aq">Search artists and songs</label><input id="aq" type="search" placeholder="Search artist or song" autocomplete="off">
<label class="sr" for="ag">Genre</label><select id="ag"><option value="">All genres</option>{"".join(f'<option>{esc(g)}</option>' for g in genres)}</select></form>
<div class="chips" id="ar" aria-label="Region"><button type="button" class="chip on" data-r="">All</button><button type="button" class="chip" data-r="Naija">🇳🇬 Naija</button><button type="button" class="chip" data-r="Africa">Africa</button><button type="button" class="chip" data-r="USA">🇺🇸 USA</button></div>
<p class="mut small" id="acount" aria-live="polite"></p>
</section>
<section class="card pad" id="featured"><h2>Featured: Temi Mills <span class="bdg o">Olificec</span></h2>{feat}</section>
<section class="card pad" id="trending"><h2>Trending</h2><ol class="tr">{tl}</ol></section>
<div class="card pad pa-slot" data-partner-ads data-placement="artists" hidden></div>
<section class="card pad" id="new"><h2>New on Olificec</h2><div class="sl" id="newlist">{"".join(card(s) for s in sorted(songs, key=lambda s: (s.get("added", ""), -s.get("rank", 0)), reverse=True)[:8])}</div></section>
<section class="card pad" id="promoted"><h2>Promoted picks</h2><div class="sl">{"".join(card(s) for s in promo[:12])}</div></section>
<section class="card pad" id="all"><h2>All songs <small class="mut">({len(songs)})</small></h2><div class="sl" id="alist">{"".join(card(s) for s in allsongs)}</div><p class="mut" id="anone" hidden>No songs match. Try another name or genre.</p></section>
<section class="card pad" id="az"><h2>Artists A–Z</h2><div class="az">{"".join(f'<a href="#all" data-a="{esc(a.lower())}">{esc(a)}</a>' for a in artists)}</div></section>
<section class="card pad cta"><h2>Put your song on Olificec</h2>{FREE_LINE}<a class="btn" href="/upload.html">Upload your song free</a></section>'''
    return page("Artists & Songs: Play Naija and US Hits Free | Olificec", "Browse every artist on Olificec: play official videos and tracks from Wizkid, Davido, Tems, Burna Boy, Kendrick Lamar and new independent artists. Free promotion for every artist.",
                "/artists.html", "/artists.html", main, CSP, ld=[ld], js=f'<script src="/js/olf-link.js?v={V}" defer></script>\n<script src="/js/artists.js?v={V}" defer></script>\n<script src="/js/partner-ads.js?v={V}" defer></script>\n')

def promo_block(songs):
    picks = [s for s in songs if s.get("featured")][:1] + [s for s in songs if s.get("promote") and not s.get("featured")][:7]
    cards = "".join(f'<a class="pc" href="/song/{s["slug"]}.html#play" aria-label="Play {esc(s["title"])} by {esc(s["artist"])}"><span class="cv">{thumb(s, 96)}<span class="bdg">{"Olificec" if s.get("origin") == "olificec" else "Promoted"}</span></span><b>{esc(s["title"])}</b><small>{esc(s["artist"])}</small><span class="tp">▶ Tap to play</span></a>' for s in picks)
    return (f'<!--PROMO--><section class="card pad promo" id="promoted" aria-label="Promoted on Olificec"><h2>Promoted on Olificec <a href="/artists.html">All artists</a></h2>'
            f'<div class="pcs">{cards}</div><p class="mut small" style="margin:8px 0 0">Free promotion for every artist. <a href="/upload.html">Upload your song</a> · <a href="/advertise.html">Advertise with us</a></p></section><!--/PROMO-->')


# ---------------- static pages: upload, advertise, takedown, play ----------------
FORM_CSP_ADD = " https://www.youtube.com https://open.spotify.com https://soundcloud.com https://creators.audiomack.com"
def form_csp():
    return re.sub(r"connect-src ([^;]+);", lambda m: "connect-src " + m.group(1) + FORM_CSP_ADD + ";", CSP)

def genre_opts():
    return "".join(f"<option>{esc(g)}</option>" for g in GENRES)

def upload_page():
    main = f"""<section class="card pad"><h1>Upload your song</h1>
<p class="mut" style="margin:0">Put your music in front of Naija and worldwide fans on Olificec. Paste your official link and we fill in the details for you.</p>
{FREE_LINE}
<p class="mut small" style="margin:0">Uploads are always free. You never pay to share your music.</p></section>
<section class="card pad"><form class="frm" id="up" novalidate>
<label for="uLink">Official link to your song</label>
<input id="uLink" type="url" required maxlength="500" placeholder="https://audiomack.com/… or soundcloud.com/… or youtube.com/…" inputmode="url" autocomplete="off">
<p class="hint">Audiomack, SoundCloud, YouTube, Spotify, Google Drive (shared "Anyone with the link") or Archive.org. We read the title and artwork from it automatically. Olificec has no paid storage, so audio files stay on your own link.</p>
<p class="hint" id="uDetect" aria-live="polite"></p>
<label for="uArtist">Artist name</label><input id="uArtist" required maxlength="80" autocomplete="off">
<label for="uTitle">Song title</label><input id="uTitle" required maxlength="120" autocomplete="off">
<label for="uGenre">Genre</label><select id="uGenre" required><option value="">Choose a genre</option>{genre_opts()}</select>
<label for="uCover">Cover art (required)</label>
<input id="uCover" type="file" accept="image/jpeg,image/png,image/webp">
<p class="hint">Square image works best. We shrink it on your phone before sending. If your link has official artwork we use it unless you pick a file.</p>
<div class="prev" id="uPrev" hidden><img id="uPrevImg" alt="Cover preview" width="96" height="96"><span class="mut small" id="uPrevTx"></span></div>
<label for="uDesc">Short description (optional)</label><textarea id="uDesc" rows="3" maxlength="600" placeholder="What is the song about? Producer, features…"></textarea>
<label for="uContact">Your email or WhatsApp (private, only Olificec sees it)</label><input id="uContact" required maxlength="120" autocomplete="email">
<input class="hp" id="uWeb" tabindex="-1" autocomplete="off" aria-hidden="true">
<label class="ck"><input type="checkbox" id="uDl"> Allow free download of this song. (Works when your link is an MP3 on Google Drive or Archive.org.)</label>
<label class="ck"><input type="checkbox" id="uRights" required> I own or control the rights to this song (or have written permission from everyone who does).</label>
<label class="ck"><input type="checkbox" id="uTerms" required> I agree to the upload terms below, including Olificec branding.</label>
<div class="terms"><b>Upload terms</b><ul>
<li>Uploading and featuring your song is free. No fees, no tokens, no payment of any kind.</li>
<li>You confirm you own or control the rights. Songs that break someone's copyright are removed (see <a href="/dmca.html">Copyright &amp; takedown</a>).</li>
<li>Every song is checked by Olificec before it goes live. We may decline any upload.</li>
<li>Your song page and share image carry the Olificec signature (logo frame and olificec.dpdns.org). Your cover art is shown as you sent it, never with our logo on top.</li>
<li>If you allow free download, Olificec keeps one copy of your MP3 for downloads. The file is named "Artist - Title [olificec.dpdns.org].mp3" and its tags get the comment and link olificec.dpdns.org. Your audio is never changed and no voice tag is added.</li>
<li>Ask us any time to edit or remove your song: ogmakeway@gmail.com.</li></ul></div>
{FREE_LINE}
<button class="btn" type="submit" id="uSend" style="margin-top:8px">Send my song for review</button>
<div id="uMsg" class="msg" hidden role="status"></div>
</form></section>"""
    return page("Upload Your Song Free | Olificec Music Promotion", "Independent artist? Upload your song to Olificec for free promotion to Naija and worldwide fans. Paste your Audiomack, SoundCloud, YouTube or Spotify link.",
                "/upload.html", "/upload.html", main, form_csp(), js=f'<script src="/js/olf-link.js?v={V}" defer></script>\n<script src="/js/upload.js?v={V}" defer></script>\n')

def advertise_page():
    try: pr = json.load(open(P("data", "ad-prices.json"), encoding="utf-8"))
    except Exception: pr = {}
    places = pr.get("placements") or []
    price, days, dlabel = int(pr.get("price") or 12500), int(pr.get("days") or 30), pr.get("duration_label") or "1 month"
    usd, maxm = pr.get("usd_price") or 8, int(pr.get("max_months") or 12)
    naira = lambda n: "₦{:,}".format(n)
    OFFER = f"${usd} per month (about {naira(price)}) — buy more months to run longer"
    MONTHS = "".join(f'<option value="{m}">{m} month{"s" if m > 1 else ""} · {naira(price * m)}</option>' for m in range(1, maxm + 1))
    NOTICE = f'<p class="free">Promoting your music is free. Ad posts are paid: {OFFER}.</p>'
    main = f"""<section class="card pad"><h1>Advertise with Olificec</h1>
<p class="mut" style="margin:0 0 6px">Reach young Afrobeats and Naija music fans with your brand, data or airtime offer, app, product, show or event, across olificec.dpdns.org, song pages and Temi Mills' pages.</p>
{NOTICE}
<p class="mut small" style="margin:0">Artists: putting your song on Olificec is free. <a href="/upload.html" style="color:#d71920">Upload your song</a>.</p></section>
<section class="card pad"><h2>Ad options</h2>
<div class="sl"><div class="sc"><span class="tx"><b>Banner spot · {OFFER}</b><small style="white-space:normal">Your banner on the homepage, artists page or song pages, linking to your offer.</small></span></div>
<div class="sc"><span class="tx"><b>Sponsored post</b><small style="white-space:normal">A clearly labelled feature about your brand on Olificec Music News.</small></span></div>
<div class="sc"><span class="tx"><b>Music &amp; event sponsorship</b><small style="white-space:normal">"Powered by" credit on releases, the Fan Vote and Temi Mills shows in Lagos.</small></span></div></div>
<p class="mut small">All ads are labelled "Sponsored". We don't run gambling, adult, investment-doubling or get-rich-quick ads.</p></section>
<section class="card pad" id="book"><h2>Post an ad</h2>
{NOTICE}
<form class="frm" id="ad" novalidate>
<label for="aTitle">Ad title / brand name</label><input id="aTitle" required maxlength="80">
<label for="aImg">Ad image</label><input id="aImg" type="file" accept="image/jpeg,image/png,image/webp">
<p class="hint">Wide (728×90) or square (300×250) banner. We shrink it on your phone. Or paste an image link:</p>
<input id="aImgUrl" type="url" maxlength="500" placeholder="https://… (optional)">
<div class="prev" id="aPrev" hidden><img id="aPrevImg" alt="Ad preview" width="96" height="96"></div>
<label for="aLink">Where the ad should go (https link)</label><input id="aLink" type="url" required maxlength="500" placeholder="https://">
<label for="aPlace">Placement</label><select id="aPlace" required>{"".join(f'<option value="{esc(x["id"])}">{esc(x["label"])}</option>' for x in places)}</select>
<label for="aMonths">How many months</label><select id="aMonths">{MONTHS}</select>
<p class="tok" id="aCost" aria-live="polite" data-price="{price}" data-days="{days}" data-usd="{usd}"><b>Price:</b> <span>{OFFER}</span><br><small class="mut" id="aRun">Your ad starts when payment is confirmed and ends by itself when its paid months are over.</small></p>
<label for="aContact">Your email or WhatsApp (private)</label><input id="aContact" required maxlength="120">
<input class="hp" id="aWeb" tabindex="-1" autocomplete="off" aria-hidden="true">
<label class="ck"><input type="checkbox" id="aOk" required> My ad is honest and legal, and I agree it is labelled "Sponsored".</label>
{NOTICE}
<p class="mut small" style="margin:0" id="aPayNote">Online payment is coming soon. For now, send your request and Olificec contacts you with how to pay; your ad goes live as soon as payment is confirmed. Never send money to anyone who is not Olificec (ogmakeway@gmail.com).</p>
<button class="btn" type="submit" id="aSend" style="margin-top:8px">Send ad request</button>
<div id="aMsg" class="msg" hidden role="status"></div></form></section>
<section class="card pad" id="banner"><h2>Our banner for partner sites</h2><p class="mut small">Paste this plain image link into your page (no scripts, no tracking).</p>
<p><a href="https://olificec.dpdns.org/" target="_blank" rel="noopener"><img src="/images/olificec-banner-300x250.png" width="300" height="250" alt="Olificec Music: Afrobeats, Naija music news and Temi Mills" loading="lazy" style="max-width:100%;height:auto"></a></p>
<textarea readonly rows="3" style="width:100%;font:12px monospace" aria-label="Banner code">&lt;a href="https://olificec.dpdns.org/"&gt;&lt;img src="https://olificec.dpdns.org/images/olificec-banner-300x250.png" width="300" height="250" alt="Olificec Music"&gt;&lt;/a&gt;</textarea></section>"""
    return page("Advertise with Olificec | Reach Naija music fans", f"Advertise your brand, offer, app or event to Afrobeats and Naija music fans on Olificec. Promoting your music is free; ad posts are {OFFER}.",
                "/advertise.html", "/advertise.html", main, form_csp(), js=f'<script src="/js/olf-link.js?v={V}" defer></script>\n<script src="/js/advertise.js?v={V}" defer></script>\n',
                extra='<style>.tok{margin:12px 0 0;padding:10px 12px;border:1px dashed #d71920;border-radius:10px}</style>\n')

def dmca_page():
    main = """<section class="card pad"><h1>Copyright &amp; takedown (DMCA)</h1>
<p>Olificec respects artists' rights. We only play music through the rights holder's own official players (YouTube, Audiomack, SoundCloud, Spotify) or files the artist uploaded themselves. We do not copy or host other artists' recordings without their permission, and downloads are offered only when the artist allows it.</p>
<h2>Report a song or page</h2>
<p>If you own the rights to something on Olificec and want it removed or changed, email <a href="mailto:ogmakeway@gmail.com?subject=Copyright%20takedown%20request" style="color:#d71920;font-weight:700">ogmakeway@gmail.com</a> with:</p>
<ol><li>The Olificec page link (for example olificec.dpdns.org/song/…).</li>
<li>The work you own and proof you own or represent it.</li>
<li>Your name, contact details and a statement that you believe in good faith the use is not authorised.</li>
<li>A statement that the information is accurate and you are the owner or authorised to act for the owner.</li></ol>
<p>We act on valid notices quickly, usually within 48 hours, and remove the page or song. Artists who uploaded a song can reply with a counter-notice to the same address.</p>
<h2>Artists</h2><p>Want your own song edited or taken down? Email us from the contact you used when uploading. Putting your music on Olificec is free: <a href="/upload.html" style="color:#d71920">upload your song</a>.</p>
<p class="mut small">Olificec Music Entertainment · Ikorodu, Lagos, Nigeria · ogmakeway@gmail.com</p></section>"""
    return page("Copyright & Takedown (DMCA) | Olificec", "How to report a copyright issue or request a takedown on Olificec Music. Contact ogmakeway@gmail.com.", "/dmca.html", "/dmca.html", main, CSP)

def play_page():
    main = """<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/artists.html">Artists</a></nav>
<article class="card pad song-pg" id="pp"><div class="sk" style="height:28px;width:70%"></div><div class="sk" style="height:220px;margin-top:12px"></div><div class="sk" style="height:18px;margin-top:12px"></div>
<noscript><p>Please turn on JavaScript, or browse <a href="/artists.html">all artists</a>.</p></noscript></article>
<section class="card pad"><h2>More on Olificec</h2><p><a class="btn" href="/artists.html">All artists &amp; songs</a><a class="btn g" href="/upload.html">Upload your song free</a></p></section>"""
    return page("Now playing | Olificec", "Play this song free on Olificec.", "/play.html", "/artists.html", main, CSP, noindex=True,
                js=f'<script src="/js/olf-link.js?v={V}" defer></script>\n<script src="/js/play.js?v={V}" defer></script>\n')

def live_ads():
    """Ads Olificec published after tokens were confirmed (Firestore liveAds) -> data/token-ads.json."""
    try:
        ads = fs_list("liveAds")
    except Exception as e:
        log("liveAds not readable:", e); return
    out = []
    for a in ads:
        img = a.get("image") or ""
        if img.startswith("data:image/"):
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(base64.b64decode(img.split(",", 1)[1]))).convert("RGB"); im.thumbnail((1200, 1200))
                os.makedirs(P("images", "ads"), exist_ok=True)
                fn = f"/images/ads/{slugify(a['_id'])}.jpg"
                im.save(P(fn.lstrip("/")), "JPEG", quality=82, optimize=True); img = fn
            except Exception as e:
                log("ad image", e); continue
        if not (img.startswith("/") or img.startswith("https://")) or not str(a.get("link", "")).startswith("https://"): continue
        out.append({"partner": a.get("title", "")[:80], "image": img if img.startswith("/") else "", "image_url": img if img.startswith("https://") else "",
                    "link": a["link"], "alt": a.get("title", "")[:80], "placement": a.get("placement", "site"), "start": a.get("start", ""), "end": a.get("end", ""), "active": a.get("active", True) is not False})
    body = json.dumps({"ads": out}, ensure_ascii=False, indent=1) + "\n"
    fp = P("data", "token-ads.json")
    if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != body:
        open(fp, "w", encoding="utf-8").write(body)


def main():
    global CH, CSP, TRENDING
    CH = chrome(); CSP = CH[4]
    songs, fs_ok = load_all()
    for s in songs:
        if s.get("origin") == "olificec" and s.get("download"):
            cp = P(s["cover_local"].lstrip("/")) if s.get("cover_local") else None
            if tag_mp3(P(s["download"].lstrip("/")), s, cp): log("tagged", s["download"])
        host_artist_download(s)
        make_og(s)
    TRENDING = sorted(songs, key=lambda s: (-s.get("plays", 0), s.get("rank", 999), s["title"]))
    for i, s in enumerate(TRENDING): s["trend"] = i + 1
    os.makedirs(P("song"), exist_ok=True)
    keep = set()
    for s in songs:
        name = s["slug"] + ".html"; keep.add(name)
        html_ = song_page(s, songs)
        fp = P("song", name)
        old = open(fp, encoding="utf-8").read() if os.path.exists(fp) else ""
        if old != html_:
            open(fp, "w", encoding="utf-8").write(html_)
            if old: s["updated"] = TODAY
    for f in os.listdir(P("song")):
        if f.endswith(".html") and f not in keep and (fs_ok or True):
            os.remove(P("song", f)); log("removed", f)
    for f in os.listdir(P("images", "og")):
        if f.rsplit(".", 1)[0] not in {s["slug"] for s in songs}: os.remove(P("images", "og", f))
    open(P("artists.html"), "w", encoding="utf-8").write(artists_page(songs))
    for name, fn in (("upload.html", upload_page), ("advertise.html", advertise_page), ("dmca.html", dmca_page), ("play.html", play_page)):
        open(P(name), "w", encoding="utf-8").write(fn())
    live_ads()
    ix = open(P("index.html"), encoding="utf-8").read()
    ix2 = re.sub(r"<!--PROMO-->.*?<!--/PROMO-->", lambda m: promo_block(songs), ix, flags=re.S)
    if ix2 != ix: open(P("index.html"), "w", encoding="utf-8").write(ix2)
    for s in songs:
        if s.get("origin") == "curated" and s["kind"] in OEMBED: s["oe"] = [open_url(s), s.get("cover", "")]
    pub = [{k: s.get(k) for k in ("slug", "artist", "title", "genre", "region", "kind", "src", "cover", "og", "desc", "origin", "promote", "featured", "download", "plays", "trend", "added", "updated", "channel", "links", "fs_id", "oe")} for s in TRENDING]
    for x in pub:
        x = {k: v for k, v in x.items() if v not in (None, "", {}, False) or k in ("plays",)}
    out = json.dumps({"updated": TODAY, "songs": pub}, ensure_ascii=False, indent=0, sort_keys=True)
    try:
        oldj = json.load(open(P("data", "songs.json"), encoding="utf-8"))
        if {**oldj, "updated": ""} == {**json.loads(out), "updated": ""}: out = None
    except Exception: pass
    if out: open(P("data", "songs.json"), "w", encoding="utf-8").write(out + "\n")
    # sitemap: same function the Auto-Pilot uses, so both write identical files
    sys.path.insert(0, P("scripts"))
    import auto_update
    try:
        posts = json.load(open(P("data", "blog.json"), encoding="utf-8")).get("posts", [])
        auto_update.sitemap(posts)
    except Exception as e:
        log("sitemap", e)
    print(f"songs={len(songs)} firestore={'ok' if fs_ok else 'unreachable'}")

if __name__ == "__main__":
    main()
