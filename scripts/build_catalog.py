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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import olf_bar
import build_movies
import build_tools
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://olificec.dpdns.org"
HOST = "olificec.dpdns.org"
PROJECT = "olificec-community"
API_KEY = "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo"  # public web key, same as community.js; Firestore rules protect the data
FS = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents"
UA = {"User-Agent": "Mozilla/5.0 (compatible; OlificecBot/1.0; +https://olificec.dpdns.org)", "Referer": SITE + "/"}
V = "9"
TEMI_ALT = ["Temi Mills", "TemiMills", "Temimills", "Temi Mill", "Temi Milz", "Temi Mills Music", "temimillsmusic"]
TEMI_SAME = ["https://www.youtube.com/@temimillsmusic", "https://www.tiktok.com/@temimillsmusic", "https://temimillsmusic.bandcamp.com/",
             "https://soundcloud.com/temi-mills", "https://audiomack.com/temimillsofficial", "https://bsky.app/profile/temimillsmusic.bsky.social", "https://olificecmusic.blogspot.com/"]
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
GENRES = ["Afrobeats", "Afropop", "Amapiano", "Afro-House", "Street-hop", "Hip-Hop", "R&B", "Pop", "Gospel", "Highlife", "Fuji", "Alté", "Bongo Flava", "Rumba", "Coupé-Décalé",
          "Dancehall", "Reggae", "Grime", "Drill", "Soul", "Reggaeton", "Latin Pop", "K-Pop", "Bollywood", "Bhangra", "Other"]
AFRICA = {"Naija", "Africa", "Ghana", "South Africa", "East Africa", "Francophone Africa"}
REGION_CHIPS = [("", "All"), ("Naija", "🇳🇬 Naija"), ("Africa", "Africa"), ("Ghana", "🇬🇭 Ghana"), ("South Africa", "🇿🇦 South Africa"), ("East Africa", "East Africa"),
                ("Francophone", "Francophone"), ("USA", "🇺🇸 USA"), ("UK", "🇬🇧 UK"), ("Latin", "Latin"), ("Korea", "🇰🇷 K-Pop"), ("India", "🇮🇳 India"), ("Caribbean", "Caribbean"), ("Free to download", "⬇ Free to download")]
NO_SPLIT = {"Bob Marley & The Wailers"}

def region_tags(r):
    t = [r] if r else []
    if r in AFRICA and r != "Africa": t.append("Africa")
    if r.startswith("Francophone"): t.append("Francophone")
    return "|".join(t)

_AO = {}
def artists_of(s):
    """Split 'A & B, C' into separate artists so each gets a profile page (memoised: called millions of times at 5,000+ songs)."""
    key = s["artist"]
    r = _AO.get(key)
    if r is None:
        a = key.strip()
        r = [a] if a in NO_SPLIT else [x.strip() for x in re.split(r"\s*(?:&|,)\s*", a) if x.strip()]
        _AO[key] = r
    return list(r)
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
    if s.get("found") and s.get("kind") == "youtube" and not (s.get("promote") or s.get("featured")):
        s["og"] = f"https://i.ytimg.com/vi/{s['src']}/hqdefault.jpg"; return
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
        if not s.get("desc") and s.get("origin") == "open":
            s["desc"] = (f"{s['title']} by {s['artist']}{(' from ' + s['album']) if s.get('album') else ''}, shared by the artist under {s['license']}. "
                         f"Free to play, download and share with credit. The original file is served unedited from {s['source_name']}.")
        if not s.get("desc"):
            what = "official audio" if s.get("official_audio") else "official video"
            yr = f" ({s['year']})" if s.get("year") else ""
            s["desc"] = (f"The {what} for {s['title']} by {s['artist']}{yr}, a {s['genre']} favourite from {s.get('region') or 'around the world'}, "
                         f"played from the official YouTube channel{(' ' + s['channel']) if s.get('channel') else ''}.")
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
DOMAINS_A = '<a href="/domains.html"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/></svg></span>Free artist address</a>'

def with_domains_link(h):
    """Olificec Domains: keep one 'Free artist address' link in the side menu and footer (after 'Upload a song')."""
    for start, end, link in (('<nav class="left menu"', "</nav>", DOMAINS_A), ('<footer class="foot">', "</footer>", '<a href="/domains.html">Free artist address</a>')):
        i = h.find(start)
        if i < 0: continue
        j = h.find(end, i)
        blk = h[i:j]
        if "/domains.html" in blk: continue
        k = blk.find('<a href="/upload.html">')
        k = blk.find("</a>", k) + 4 if k >= 0 else len(blk)
        h = h[:i] + blk[:k] + link + blk[k:] + h[j:]
    return h

MOVIES_SIDE = '<a href="/movies.html"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/></svg></span>Movies</a>'

LYRICS_SIDE = '<a href="/lyrics-writer.html"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13 7l4 4"/></svg></span>Lyrics Writer</a>'
APP_SIDE = '<a href="/app.html"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="7" y="2" width="10" height="20" rx="2"/><path d="M12 8v7M9 12l3 3 3-3"/></svg></span>Get the app</a>'

def with_movies_link(h):
    """Olificec Movies: one 'Movies' link in the main top nav, the side menu and the footer (index.html is only touched here, nav blocks only)."""
    for start, end, after, link in (('<nav class="tb-links" aria-label="Main">', "</nav>", '<a href="/artists.html"', '<a href="/movies.html">Movies</a>'),
                                    ('<nav class="left menu"', "</nav>", '<a href="/music-hub.html#videos">', MOVIES_SIDE),
                                    ('<footer class="foot">', "</footer>", '<a href="/artists.html">', '<a href="/movies.html">Movies</a>'),
                                    ('<nav class="left menu"', "</nav>", '<a href="/upload.html">', LYRICS_SIDE),
                                    ('<nav class="left menu"', "</nav>", '<a href="/links.html">', APP_SIDE),
                                    ('<footer class="foot">', "</footer>", '<a href="/upload.html">', '<a href="/lyrics-writer.html">Lyrics Writer</a>'),
                                    ('<footer class="foot">', "</footer>", '<a href="/links.html">', '<a href="/app.html">Get the app</a>')):
        i = h.find(start)
        if i < 0: continue
        j = h.find(end, i)
        blk = h[i:j]
        href = re.search(r'href="([^"]+)"', link).group(1)
        if href in blk: continue
        k = blk.find(after)
        k = blk.find("</a>", k) + 4 if k >= 0 else len(blk)
        h = h[:i] + blk[:k] + link + blk[k:] + h[j:]
    return h

def chrome():
    h = olf_bar.add_tab(with_movies_link(with_domains_link(open(P("index.html"), encoding="utf-8").read())))
    cut = lambda a, b: h[h.index(a): h.index(b, h.index(a)) + len(b)]
    top = cut('<a class="skip"', "</header>")
    menu = cut('<nav class="left menu"', "</nav>")
    foot = cut('<footer class="foot">', "</footer>")
    if "temimills.dpdns.org" not in foot: foot = foot.replace("</footer>", '<a href="https://temimills.dpdns.org/">Temi Mills official site</a></footer>', 1)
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
<script src="/js/compat.js?v=1" defer></script>
<link rel="stylesheet" href="/olf.css?v=9">
<link rel="stylesheet" href="/mp.css?v={V}">
{extra}{lds}</head>
'''

def page(title, desc, path, active, main, csp, aside="", og=None, ld=None, noindex=False, js="", extra="", bodycls=""):
    return olf_bar.apply(_page(title, desc, path, active, main, csp, aside, og, ld, noindex, js, extra, bodycls))  # back bar + loading line

def _page(title, desc, path, active, main, csp, aside="", og=None, ld=None, noindex=False, js="", extra="", bodycls=""):
    top, menu, foot, tabs, _ = CH
    shell = '<div class="shell">' if aside else '<div class="shell two">'
    return head(title, desc, path, csp, og, ld, noindex, extra) + f'''<body{f' class="{bodycls}"' if bodycls else ''}>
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
    return (f'<a class="sc" href="/song/{s["slug"]}.html#play" aria-label="Play {esc(s["title"])} by {esc(s["artist"])}" data-g="{esc(s["genre"])}" data-r="{esc(region_tags(s.get("region", "")))}" data-q="{q}">'
            f'<span class="cv">{thumb(s, 64, lazy)}</span><span class="tx"><b>{esc(s["title"])}</b><small>{esc(s["artist"])} · {esc(s["genre"])}</small><span>{badge1(s)}</span></span>'
            f'<span class="tp" aria-hidden="true">▶ Tap to play</span></a>')

def og_abs(s):
    return s["og"] if s.get("og", "").startswith("https://") else SITE + s.get("og", "/images/og-olificec.jpg")

AU_NAME = {"audiomack": "Audiomack", "soundcloud": "SoundCloud"}
AUCSS = ('<style>.ofr-b .acv{position:relative}.fac.au{min-height:0;display:flex;align-items:center;gap:10px;padding:12px 14px;background:#d71920;text-align:left}'
         '.fac.au .pl{position:static;margin:0;width:44px;height:44px;flex:0 0 44px;background:#fff;box-shadow:none}.fac.au .pl:after{left:17px;top:12px;border-width:10px 0 10px 15px;border-color:transparent transparent transparent #d71920}'
         '.fac.au .fl{position:static;padding:0;background:none;font-size:15px;text-align:left}.fac.au .fl small{display:block;font-weight:600;font-size:12px;opacity:.9}'
         '.vid2{margin-top:6px}.vid2>h2{font-size:17px;margin:14px 0 0}</style>\n')

def audio_player(s, eager=True):
    """Audio-style card like Adunni's: cover art + the official audio player (Audiomack or SoundCloud embed, loads on tap). Nothing is hosted or copied."""
    a = s["audio"]; k = a["kind"]; name = AU_NAME.get(k, k)
    cov = a.get("cover") or s.get("cover") or ""
    if "i.ytimg.com" in cov: cov = cov.replace("mqdefault", "hqdefault")
    img = (f'<img class="pcov" src="{esc(cov)}" alt="{esc(s["title"])} cover art" width="300" height="300"{"" if eager else " loading=lazy"} decoding="async">' if cov else "")
    h = 252 if k == "audiomack" else 166
    body = (f'<div class="acv">{img}</div><a class="fac au" href="{esc(a["url"])}" rel="noopener" role="button" data-embed="{esc(embed_url(k, a["src"]))}" data-h="{h}" data-slug="{s["slug"]}" '
            f'aria-label="Play {esc(s["title"])} by {esc(s["artist"])} (official {name} audio)"><span class="pl" aria-hidden="true"></span>'
            f'<span class="fl">▶ Play the song<small>{esc(s["artist"])} · official {name} audio, full track</small></span></a>')
    who = f'Official {name} player · <a href="{esc(a["url"])}" target="_blank" rel="noopener" style="color:#65676b;font-weight:400">{esc(a.get("via", name))}</a>'
    return (f'<figure class="ofr"><figcaption class="ofr-h"><picture><source srcset="/images/brand/olificec-signature-light-240.webp" type="image/webp">'
            f'<img src="/images/brand/olificec-signature-light-240.png" alt="Olificec Music Entertainment" width="120" height="36"></picture>'
            f'<span class="ofr-p"><i aria-hidden="true"></i>Audio on Olificec</span></figcaption>'
            f'<div class="ofr-b">{body}</div>'
            f'<div class="ofr-f"><a href="/">{HOST}</a><span>{who}</span></div></figure>')

PVCSS = ('<style>.pv{margin:12px 0;padding:12px;border-radius:12px;background:#141414;color:#f1f1f1}.pv h2{font-size:16px;margin:0 0 8px;color:#f5c542}'
         '.pv audio{width:100%;max-width:520px;display:block}.pv iframe{width:100%;max-width:520px;height:120px;border:0;border-radius:8px;display:block}'
         '.pv-l{margin:8px 0 0;font-size:13px;color:#c9cbcf}.pv-l a{color:#f5c542}.pv-row{display:flex;flex-wrap:wrap;align-items:center;gap:10px}'
         '.pv-badge img{display:block;height:40px;width:auto}.pv-b{background:#f5c542;color:#141414;border:0;border-radius:999px;padding:10px 18px;font-weight:700;font-size:15px;cursor:pointer}</style>\n')

def load_previews():
    try: return json.load(open(P("data", "audio-previews.json"), encoding="utf-8")).get("songs", {})
    except Exception: return {}

def preview_player(s):
    """Audio for songs without an official Audiomack/SoundCloud player: Audius full track, Deezer or Apple Music 30 s preview. Ids and links only."""
    v = s.get("pv") or {}; k = v.get("kind"); t = esc(s["title"]); url = esc(v.get("url", ""))
    if k == "audius":
        return (f'<section class="pv pv-au"><h2>Listen: full track</h2><iframe src="https://audius.co/embed/track/{esc(v["id"])}?flavor=compact" title="{t} on Audius" loading="lazy" allow="encrypted-media; autoplay"></iframe>'
                f'<p class="pv-l">Full track from {esc(v.get("by") or s["artist"])}&#39;s verified Audius account · <a href="{url}" target="_blank" rel="noopener">Open on Audius</a></p></section>')
    if k == "deezer":
        return (f'<section class="pv pv-dz" data-dz="{esc(v["id"])}" data-url="{url}"><h2>Listen: 30s preview</h2><div class="pv-row"><button type="button" class="pv-b">▶ Play 30s preview</button>'
                f'<audio preload="none" controls hidden></audio></div><p class="pv-l">30s preview · <a href="{url}" target="_blank" rel="noopener">Listen on Deezer</a></p></section>')
    if k == "itunes":
        return (f'<section class="pv pv-it" data-it="{esc(v["id"])}"><h2>Listen: 30s preview</h2><div class="pv-row"><audio controls preload="none" src="{esc(v["preview"])}">'
                f'<a href="{url}">Listen on Apple Music</a></audio><a class="pv-badge" href="{url}" target="_blank" rel="noopener">'
                f'<img src="/images/brand/listen-on-apple-music.svg" alt="Listen on Apple Music" width="120" height="40"></a></div>'
                f'<p class="pv-l">30s preview from Apple Music. Full song on the official video below.</p></section>')
    return ""

def csp_extend(csp):
    """Allow the preview sources on generated pages (index.html, where the base policy lives, is left as it is)."""
    add = {"script-src": " https://api.deezer.com https://itunes.apple.com", "connect-src": " https://proxy.cors.dev https://api.deezer.com https://itunes.apple.com",
           "frame-src": " https://audius.co https://commons.wikimedia.org"}
    for k, v in add.items():
        v = " " + " ".join(x for x in v.split() if x not in csp)
        if k in csp and v.strip(): csp = re.sub(k + r" ([^;]*)", lambda m: k + " " + m.group(1) + v, csp, count=1)
    return csp

def player(s, eager=True):
    """Official player, unchanged, inside an Olificec-branded frame. Loads on tap so pages stay light on cheap phones."""
    k = s["kind"]
    src_name = SRC_NAME.get(k, "")
    if k == "audio":
        dl = s.get("download") and s["src"] == s["download"]
        body = f'<audio controls preload="none" src="{esc(s["src"])}" data-slug="{s["slug"]}" aria-label="Play {esc(s["title"])}"></audio>'
        if s.get("origin") == "open" and s.get("cover"):
            body = f'<img class="pcov" src="{esc(s["cover"])}" alt="{esc(s["title"])} cover art" width="300" height="300" loading=lazy decoding="async">' + body
        if s.get("cover_local"):
            body = f'<img class="pcov" src="{esc(s["cover_local"])}" alt="{esc(s["title"])} cover art" width="300" height="300"{"" if eager else " loading=lazy"} decoding="async">' + body
        who = ("Olificec Music Entertainment" if s.get("origin") == "olificec" else
               f'{esc(s.get("license", ""))} · file from {esc(s.get("source_name", ""))}' if s.get("origin") == "open" else "Hosted by Olificec with the artist's permission")
    else:
        img = ""
        if k == "youtube":
            img = f'<img src="https://i.ytimg.com/vi/{esc(s["src"])}/hqdefault.jpg" alt="{esc(s["artist"])} – {esc(s["title"])} official video" width="480" height="360"{"" if eager else " loading=lazy"} decoding="async">'
        elif s.get("cover"):
            img = f'<img src="{esc(s["cover"])}" alt="{esc(s["title"])} cover" width="300" height="300"{"" if eager else " loading=lazy"} decoding="async">'
        else:
            img = placeholder(s, 300)
        h = {"youtube": 0, "spotify": 152, "audiomack": 252, "soundcloud": 166, "drive": 120, "archive": 140}.get(k, 160)
        body = (f'<a class="fac{" v" if k == "youtube" else ""}" href="{esc(open_url(s))}" rel="noopener" role="button" data-embed="{esc(embed_url(k, s["src"]))}" data-h="{h}" data-slug="{s["slug"]}" '
                f'aria-label="Play {esc(s["title"])} by {esc(s["artist"])} ({src_name} player)">{img}<span class="pl" aria-hidden="true"></span>'
                f'<span class="fl">Tap to play · official {src_name} player</span></a>')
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
    meta_desc = (f"{title}: play and download free ({s.get('license', '')}) on Olificec. {desc}"[:300] if s.get("origin") == "open" else None)
    meta_desc = meta_desc or f"{title}: play the official {SRC_NAME.get(s['kind'], '')} {'video' if s['kind'] == 'youtube' else 'track'} free on Olificec. {desc}"[:300]
    rec = {"@type": "MusicRecording", "@id": url + "#song", "name": s["title"], "url": url, "genre": s["genre"],
           "byArtist": {"@type": "MusicGroup", "name": s["artist"]}, "image": (SITE + s["cover"]) if s.get("cover", "").startswith("/") else s.get("cover") or og_abs(s),
           "description": desc, "isFamilyFriendly": True}
    rec["byArtist"] = [{"@type": "MusicGroup", "name": a, "url": f"{SITE}/artist/{slugify(a)}.html", "@id": f"{SITE}/artist/{slugify(a)}.html#artist"} for a in artists_of(s) + s.get("feat", [])]
    if len(rec["byArtist"]) == 1: rec["byArtist"] = rec["byArtist"][0]
    if s.get("year"): rec["datePublished"] = str(s["year"])
    if s.get("audio"):
        rec["sameAs"] = s["audio"]["url"]
    if s["kind"] == "youtube":
        rec["subjectOf"] = {"@type": "VideoObject", "name": title, "embedUrl": f"https://www.youtube-nocookie.com/embed/{s['src']}", "url": open_url(s),
                            "thumbnailUrl": f"https://i.ytimg.com/vi/{s['src']}/hqdefault.jpg", "uploadDate": s.get("added", TODAY), "description": desc}
    elif s["kind"] != "audio":
        rec["sameAs"] = open_url(s)
    if s.get("download"):
        rec["audio"] = {"@type": "AudioObject", "contentUrl": s["download"] if s["download"].startswith("https://") else SITE + s["download"], "encodingFormat": "audio/mpeg"}
    if s.get("license_url"): rec["license"] = s["license_url"]
    if s.get("origin") == "olificec":
        rec["byArtist"] = {"@type": "MusicGroup", "name": s["artist"], "@id": SITE + "/#temi", "url": f"{SITE}/artist/{slugify(s['artist'])}.html"}; rec["recordLabel"] = {"@id": SITE + "/#org"}
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
              {"@type": "ListItem", "position": 2, "name": "Artists", "item": SITE + "/artists.html"},
              {"@type": "ListItem", "position": 3, "name": artists_of(s)[0], "item": f"{SITE}/artist/{slugify(artists_of(s)[0])}.html"}, {"@type": "ListItem", "position": 4, "name": s["title"], "item": url}]}
    btns = ""
    if s.get("download") and s.get("origin") == "open":
        btns += (f'<a class="btn" href="{esc(s["download"])}" download data-dl="{s["slug"]}" rel="noopener">⬇ Download MP3 (free, {esc(s["license"])})</a>'
                 f'<a class="btn g" href="{esc(s["license_url"])}" target="_blank" rel="noopener license">Licence: {esc(s["license"])}</a>'
                 f'<a class="btn g" href="{esc(s["source_url"])}" target="_blank" rel="noopener">Source: {esc(s["source_name"])}</a>')
    elif s.get("download") and s.get("origin") in ("olificec", "artist"):
        btns += f'<a class="btn" href="{esc(s["download"])}" download="{esc(dl_name(s))}" data-dl="{s["slug"]}">⬇ Download MP3 (free)</a>'
    if s.get("origin") == "curated":
        btns += f'<a class="btn g" href="{esc(open_url(s))}" target="_blank" rel="noopener">Stream on official site ({SRC_NAME[s["kind"]]})</a>'
    elif s.get("origin") != "open":
        for name, l in (s.get("links") or {}).items():
            btns += f'<a class="btn g" href="{esc(l)}" target="_blank" rel="noopener">{esc(name)}</a>'
    if not s.get("links") and s["kind"] not in ("audio",) and s.get("origin") != "curated":
        btns += f'<a class="btn g" href="{esc(open_url(s))}" target="_blank" rel="noopener">Open on {SRC_NAME[s["kind"]]}</a>'
    mine = set(artists_of(s))
    same = [x for x in songs if mine & set(artists_of(x)) and x["slug"] != s["slug"]][:4]
    more = [x for x in PICKS if x["slug"] != s["slug"] and x not in same][:6]
    src_note = ("This song is hosted by Olificec Music Entertainment." if s.get("origin") == "olificec" else
                f'Credit: {esc(s["artist"])}. Shared by the artist under <a href="{esc(s.get("license_url", ""))}" rel="license noopener" target="_blank">{esc(s.get("license", ""))}</a>; '
                f'the original file is served unedited from <a href="{esc(s.get("source_url", ""))}" rel="noopener" target="_blank">{esc(s.get("source_name", ""))}</a>.' if s.get("origin") == "open" else
                "Uploaded by the artist, who owns or controls the rights." if s.get("origin") == "artist" else
                f"Played from the rights holder's official {SRC_NAME[s['kind']]} page. Olificec does not host or copy this recording.")
    main = f'''<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/artists.html">Artists</a> › <a href="/artist/{slugify(artists_of(s)[0])}.html">{esc(artists_of(s)[0])}</a> › <span>{esc(s["title"])}</span></nav>
<article class="card pad song-pg">
<h1>{esc(s["artist"])} – {esc(s["title"])}</h1>
<p class="byl">By {byline(s)}{f' · {s["year"]}' if s.get("year") else ""}</p>
<p class="meta">{badge(s)}<span class="bdg g">{esc(s["genre"])}</span>{f'<span class="bdg g">{esc(s.get("region"))}</span>' if s.get("region") else ""}</p>
<p class="plc" data-plays="{s["slug"]}">{fmt_plays(s.get("plays", 0)) if s.get("plays", 0) >= 10 or not s.get("found") else "New on Olificec"}</p>
{(audio_player(s) + f'<div class="vid2"><h2>Watch the official video</h2>{player(s, eager=False)}</div>') if s.get("audio") else (preview_player(s) + player(s)) if s.get("pv") else player(s)}
<p class="desc">{esc(desc)}</p>
<div class="acts2">{btns}</div>
{share(s)}
<p class="mut small">{src_note} Rights issue? <a href="/dmca.html">Copyright &amp; takedown</a>.</p>
</article>
{f'<section class="card pad"><h2>More from {esc(s["artist"])}</h2><div class="sl">{"".join(card(x) for x in same)}</div></section>' if same else ""}
{(lambda fa: f'<section class="card pad"><h2>More {esc(s["genre"])}</h2><div class="sl">{"".join(card(x) for x in fa)}</div><p class="mut small"><a href="/charts.html">See what is trending</a></p></section>' if fa else "")(fans_also(s, songs))}
<section class="card pad yml"><h2>You might like</h2><div class="sl">{"".join(card(x) for x in might_like(s, [slugify(a) for a in artists_of(s) + s.get("feat", [])]))}</div></section>
<section class="card pad"><h2>Artist profile</h2><p>{" ".join(f'<a class="btn g" href="/artist/{slugify(a)}.html">{esc(a)} – all songs &amp; bio</a>' for a in artists_of(s) + s.get("feat", []))}</p></section>
<div class="card pad pa-slot" data-partner-ads data-placement="songs" hidden></div>
<section class="card pad"><h2>Picks on Olificec</h2><div class="sl">{"".join(card(x) for x in more)}</div><p><a class="btn g" href="/charts.html">Trending charts</a> <a class="btn g" href="/artists.html">All artists &amp; songs</a></p></section>
<section class="card pad cta"><h2>Are you an artist?</h2>{FREE_LINE}<a class="btn" href="/upload.html">Upload your song free</a></section>'''
    return page(f"{title} | Olificec", meta_desc, path, "/artists.html", main, CSP, og=og_abs(s), ld=[{"@context": "https://schema.org", "@graph": [rec, crumbs]}],
                extra=CHCSS + (AUCSS if s.get("audio") else "") + (PVCSS if s.get("pv") and not s.get("audio") else ""), js=(f'<script src="/js/preview.js?v=1" defer></script>\n' if s.get("pv") and not s.get("audio") else "") + f'<script src="/js/song.js?v={V}" defer></script>\n<script src="/js/partner-ads.js?v={V}" defer></script>\n<script src="/js/plays.js?v={AV}" defer></script>\n')

ALL_MAX = 600
# ---------------- search index (fuzzy search + live suggestions in /js/olf-search.js) ----------------
def skey(t):
    """Search key, same as okey() in /js/olf-search.js: no accents, lowercase, letters and digits only (so 'zino leesky' = 'zinoleesky')."""
    return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower())

def sphon(k):
    """Sound-alike key, same as ophon() in /js/olf-search.js: tion/shun, ph/f, ck/k, oo/u, z/s, y/i, double letters once."""
    for x, y in (("tion", "shun"), ("ph", "f"), ("ck", "k"), ("oo", "u"), ("z", "s"), ("y", "i")): k = k.replace(x, y)
    return re.sub(r"(.)\1+", r"\1", k)

def write_search_index(songs):
    """data/search-index.json: artists and songs with precomputed keys, so phones never normalise 5,000+ titles while typing."""
    try: al = json.load(open(P("data", "artist-aliases.json"), encoding="utf-8")).get("artists", {})
    except Exception: al = {}
    plays = {}
    for s in songs:
        for a in artists_of(s): plays[slugify(a)] = plays.get(slugify(a), 0) + s.get("plays", 0)
    arts = []
    for a in sorted(ARTISTS.values(), key=lambda a: (-plays.get(a["slug"], 0), -len(a["songs"]), a["name"].lower())):
        if not (a["songs"] or a.get("feat") or a["videos"]): continue
        names = list(dict.fromkeys((al.get(a["slug"], {}).get("aliases") or []) + ((WD.get(a["slug"]) or {}).get("aliases") or [])))
        keys = sorted({skey(x) for x in names if len(skey(x)) >= 3} - {skey(a["name"])})
        ph = a.get("photo") or ""
        if ph.startswith("https://thumb.wikimedia.org/") or ph.startswith("https://upload.wikimedia.org/"):
            ph = re.sub(r"/(\d{3,4})px-", "/120px-", ph) if "/thumb/" in ph else ph
        arts.append([a["slug"], a["name"], skey(a["name"]), sphon(skey(a["name"])), ph, len(a["songs"]) + len(a.get("feat", [])), keys])
    sl = []
    for s in TRENDING:
        t = FEAT_RX.sub("", s["title"]).strip() or s["title"]
        sl.append([s["slug"], s["title"], s["artist"], skey(t), skey(s["artist"]), " ".join(slugify(x) for x in artists_of(s) + s.get("feat", []))])
    trend = []
    for a in arts[:6]: trend.append(a[1])
    for s in TRENDING[:4]: trend.append(FEAT_RX.sub("", s["title"]).strip())
    mv = build_movies.search_rows(MOVIES, skey, sphon) if MOVIES else []
    body = json.dumps({"v": 1, "a": arts, "s": sl, "t": trend[:10], "m": mv}, ensure_ascii=False, separators=(",", ":")) + "\n"
    fp = P("data", "search-index.json")
    if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != body: open(fp, "w", encoding="utf-8").write(body)

MOVIES = []
ML = {}
def _ml_maps():
    if ML: return ML
    ba, bg = {}, {}
    for x in TRENDING:
        x["_as"] = {slugify(a) for a in artists_of(x) + x.get("feat", [])}
        for a in x["_as"]: ba.setdefault(a, []).append(x)
        g = bg.setdefault(x["genre"], [])
        if len(g) < 150: g.append(x)
    ML["a"], ML["g"] = ba, bg
    return ML

def might_like(cur, pool_artists, n=8, excl=()):
    """'You might like': same artist, featured artists, genre and region, most played first. Built into the page (no tracking)."""
    m = _ml_maps(); mine = set(pool_artists); ex = set(excl)
    cand, seen_c = [], set()
    for a in list(mine)[:12]:
        for x in m["a"].get(a, [])[:30]:
            if x["slug"] not in seen_c: seen_c.add(x["slug"]); cand.append(x)
    for x in m["g"].get(cur.get("genre"), []):
        if x["slug"] not in seen_c: seen_c.add(x["slug"]); cand.append(x)
    cand = [x for x in cand if x["slug"] != cur.get("slug") and not ({slugify(a) for a in artists_of(x)} & ex)]
    def sc(x):
        return (3 * bool(x["_as"] & mine) + 2 * (x["genre"] == cur.get("genre")) + (1 if x.get("region") and x.get("region") == cur.get("region") else 0), x.get("plays", 0), -x.get("trend", 0))
    res, seen = [], {}
    for x in sorted(cand, key=sc, reverse=True):
        k = artists_of(x)[0]
        if seen.get(k, 0) >= 2: continue
        seen[k] = seen.get(k, 0) + 1; res.append(x)
        if len(res) >= n: break
    return res

def load_street_pop():
    try: return json.load(open(P("data", "street-pop.json"), encoding="utf-8"))
    except Exception as e: log("street-pop", e); return {"sections": []}

def sp_tagline(slug):
    for sec in STREETPOP.get("sections", []):
        for x in sec["artists"]:
            if slugify(x["name"]) == slug: return x.get("tagline", "")
    return ""

SPCSS = ('<style>.ap-says{margin:8px 0 0;font-size:15px;color:#f1f1f1}.ap-says b{color:#f5c542}.sp-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}'
         '.sp-a{display:flex;flex-direction:column;gap:4px;padding:10px;border-radius:12px;background:rgba(128,128,128,.08);text-decoration:none;color:inherit}'
         '.sp-a img,.sp-a .ap-in{width:96px;height:96px;border-radius:50%;object-fit:cover;display:flex;align-items:center;justify-content:center;font-size:32px;font-weight:700;background:#222;color:#f5c542}'
         '.sp-a b{font-size:16px}.sp-a small{color:#8a8d91}.sp-a i{font-style:normal;font-size:13px;line-height:1.35}</style>\n')

def street_pop_page():
    """/street-pop.html: Olificec's street-pop focus artists in three groups, with Olificec's own one-line take on each."""
    secs = ""; items = []
    for sec in STREETPOP.get("sections", []):
        cards = ""
        for x in sec["artists"]:
            sl = slugify(x["name"]); a = ARTISTS.get(sl)
            n = len(a["songs"]) if a else 0; nf = len(a.get("feat", [])) if a else 0
            ph = a.get("photo") if a else ""
            img = (f'<img src="{esc(ph)}" alt="{esc(x["name"])}" width="96" height="96" loading="lazy" decoding="async">' if ph else
                   f'<span class="ap-in" role="img" aria-label="{esc(x["name"])}">{esc(initials(x["name"]))}</span>')
            cnt = f"{n} official song{'s' if n != 1 else ''}" if n else (f"Featured on {nf} song{'s' if nf != 1 else ''}" if nf else "Songs coming soon")
            inner = f'{img}<b>{esc(x["name"])}</b><small>{cnt}</small><i>{esc(x.get("tagline", ""))}</i>'
            cards += (f'<a class="sp-a" href="/artist/{sl}.html">{inner}</a>' if a and (n or nf) else f'<div class="sp-a">{inner}</div>')
            if a and (n or nf): items.append({"@type": "ListItem", "position": len(items) + 1, "url": f"{SITE}/artist/{sl}.html", "name": x["name"]})
        secs += f'<section class="card pad"><h2>{esc(sec["title"])}</h2><div class="sp-grid">{cards}</div></section>\n'
    ld = {"@context": "https://schema.org", "@graph": [{"@type": "CollectionPage", "@id": SITE + "/street-pop.html", "url": SITE + "/street-pop.html",
          "name": "Naija Street-Pop on Olificec", "isPartOf": {"@id": SITE + "/#site"}}, {"@type": "ItemList", "name": "Street-pop artists", "itemListElement": items}]}
    main = f'''<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/artists.html">Artists</a> › <span>Street-Pop</span></nav>
<section class="card pad"><h1>Naija Street-Pop</h1><p class="mut" style="margin:0">The voices of Lagos street-hop and street-pop, from the leaders to the new wave and the veterans who built the sound. Every song plays from the artist&#39;s own official or label YouTube channel. The one-liners are Olificec&#39;s own take.</p></section>
{secs}<section class="card pad"><p><a class="btn g" href="/charts.html">Olificec Charts</a> <a class="btn g" href="/artists.html">All artists &amp; songs</a></p></section>'''
    return page("Naija Street-Pop: Zinoleesky, Asake, Bella Shmurda, Olamide & more | Olificec",
                "Olificec's street-pop guide: Zinoleesky, Asake, Bella Shmurda, FOLA, Ayo Maff, Shallipopi, Olamide, Zlatan, BNXN and more, with official songs from their own channels.",
                "/street-pop.html", "/artists.html", main, CSP, ld=[ld], extra=SPCSS)

def artists_page(songs):
    temi = [s for s in songs if s.get("featured")]
    promo = [s for s in songs if s.get("promote") and not s.get("featured")]
    allsongs = sorted(songs, key=lambda s: (s["artist"].lower(), s["title"].lower()))
    genres = [g for g in GENRES if any(s["genre"] == g for s in songs)] + sorted({s["genre"] for s in songs} - set(GENRES))
    tl = "".join(f'<li><span class="n">{i + 1}</span>{card(s)}</li>' for i, s in enumerate((trending_now(songs, 10) + [x for x in TRENDING if not x.get("plays24")])[:10]))
    feat = "".join(f'''<div class="ft">{thumb(s, 72, lazy=False)}<div class="tx"><a href="/song/{s["slug"]}.html"><b>{esc(s["title"])}</b></a><small>{esc(s["artist"])} · {esc(s["genre"])}</small>
<audio controls preload="none" src="{esc(s["src"])}" data-slug="{s["slug"]}" aria-label="Play {esc(s["title"])}"></audio>
<a class="btn" href="{esc(s["download"])}" download="{esc(dl_name(s))}" data-dl="{s["slug"]}">⬇ Download MP3</a></div></div>''' for s in temi)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": SITE + "/artists.html", "url": SITE + "/artists.html", "name": "Artists & Songs on Olificec",
         "isPartOf": {"@id": SITE + "/#site"}, "about": "Free music promotion for independent and established artists"},
        {"@type": "ItemList", "name": "Trending on Olificec", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/song/{s['slug']}.html", "name": f"{s['artist']} – {s['title']}"} for i, s in enumerate(TRENDING[:10])]}]}
    main = f'''<section class="card pad"><h1>Artists &amp; Songs</h1>
<p class="mut" style="margin:0 0 6px">Free promotion for every artist worldwide. Play {len(songs)} songs by {len(ARTISTS)} artists, from Naija street-hop and amapiano to K-pop, Bollywood, reggaeton and new independent acts. Official players only; downloads only when the artist uploads the song here.</p>
{FREE_LINE}
<form class="srch" role="search" id="asf"><label class="sr" for="aq">Search artists and songs</label><input id="aq" type="search" placeholder="Search artist or song" autocomplete="off">
<label class="sr" for="ag">Genre</label><select id="ag"><option value="">All genres</option>{"".join(f'<option>{esc(g)}</option>' for g in genres)}</select></form>
<div class="chips" id="ar" aria-label="Region">{"".join(f'<button type="button" class="chip{" on" if not r else ""}" data-r="{esc(r)}">{esc(l)}</button>' for r, l in REGION_CHIPS if not r or any(r in region_tags(s.get("region", "")).split("|") for s in songs))}</div>
<p class="mut small" id="acount" aria-live="polite"></p>
<p style="margin:6px 0 0"><a class="btn g" href="/street-pop.html">🔥 Naija Street-Pop: Zinoleesky, Asake, Olamide &amp; more</a></p>
</section>
<section class="card pad" id="featured"><h2>Featured: Temi Mills <span class="bdg o">Olificec</span></h2>{feat}</section>
<section class="card pad" id="trending"><h2>Trending Now <small class="mut">(Olificec plays, last 24 h)</small> <a href="/charts.html" style="font-size:14px">Charts</a></h2><ol class="tr">{tl}</ol></section>
<section class="card pad" id="free"><h2>⬇ Free to download</h2><p class="mut small" style="margin:0 0 8px">Openly licensed tracks (CC0, public domain, CC BY, CC BY-SA, CC BY-ND) that anyone may share. Each file is unedited from its source; credit, licence and source are on every song page.</p><div class="sl">{"".join(card(x) for x in [x for x in songs if x.get("origin") == "open"][:12])}</div><p><a class="btn g" href="/artists.html?r=free" data-free>All free downloads ({sum(1 for x in songs if x.get("origin") == "open")})</a></p></section>
<div class="card pad pa-slot" data-partner-ads data-placement="artists" hidden></div>
<section class="card pad" id="new"><h2>New on Olificec</h2><div class="sl" id="newlist">{"".join(card(s) for s in sorted(songs, key=lambda s: (s.get("added", ""), -s.get("rank", 0)), reverse=True)[:8])}</div></section>
<section class="card pad" id="promoted"><h2>Promoted picks</h2><div class="sl">{"".join(card(s) for s in promo[:12])}</div></section>
<section class="card pad" id="all"><h2>All songs <small class="mut">({len(songs)})</small></h2><div class="sl" id="alist">{"".join(card(s) for s in allsongs[:ALL_MAX])}</div>{f'<p class="mut small">Showing {ALL_MAX} of {len(songs)} songs here. <a href="/search.html">Search all {len(songs)} songs</a> or open an artist below.</p>' if len(allsongs) > ALL_MAX else ""}<p class="mut" id="anone" hidden>No songs match. Try another name or genre.</p></section>
<section class="card pad" id="az"><h2>Artists A–Z <small class="mut">({len(ARTISTS)})</small></h2><div class="az">{"".join(f'<a href="/artist/{a["slug"]}.html">{esc(a["name"])}</a>' for a in sorted(ARTISTS.values(), key=lambda a: a["name"].lower()))}</div></section>
<section class="card pad cta"><h2>Put your song on Olificec</h2>{FREE_LINE}<a class="btn" href="/upload.html">Upload your song free</a><a class="btn g" href="/upload-video.html">Upload your video free</a> <a href="/videos.html">Olificec Videos</a></section>'''
    return page("Artists & Songs: World Music Free | Olificec", f"Browse {len(ARTISTS)} artists on Olificec: official videos from Afrobeats, amapiano, Ghana, East Africa, hip-hop, UK, Latin, K-pop, Bollywood, gospel and reggae, plus new independent artists. Free promotion for every artist worldwide.",
                "/artists.html", "/artists.html", main, CSP, ld=[ld], js=f'<script src="/js/olf-link.js?v={V}" defer></script>\n<script src="/js/artists.js?v={V}" defer></script>\n<script src="/js/partner-ads.js?v={V}" defer></script>\n')

def promo_block(songs):
    """Homepage lead: free worldwide promotion banner, upload CTA, then world picks (one per region, rotating daily) with new/independent uploads first."""
    indie = [s for s in songs if s.get("origin") == "artist"][:4]
    regions = [r for r, _ in REGION_CHIPS if r and r not in ("Africa", "Francophone")] + ["Francophone Africa", "Francophone Europe"]
    day = int(datetime.now(timezone.utc).strftime("%j"))
    world = []
    for r in regions:
        pool = [s for s in TRENDING if s.get("region") == r and s.get("origin") == "curated"]
        if pool: world.append(pool[day % len(pool)])
    temi = [s for s in songs if s.get("featured")][:1]
    picks = (indie + world[:3] + temi + world[3:])[:12]
    def pc(s):
        lab = "New artist" if s.get("origin") == "artist" else "Olificec" if s.get("origin") == "olificec" else (s.get("region") or "World")
        return (f'<a class="pc" href="/song/{s["slug"]}.html#play" aria-label="Play {esc(s["title"])} by {esc(s["artist"])}"><span class="cv">{thumb(s, 96)}<span class="bdg">{esc(lab)}</span></span>'
                f'<b>{esc(s["title"])}</b><small>{esc(s["artist"])}</small><span class="tp">▶ Tap to play</span></a>')
    return (f'<!--PROMO--><section class="card pad promo" id="promoted" aria-label="Free promotion for every artist worldwide">'
            f'<div class="wpb"><b>Free promotion for every artist worldwide</b><span>{len(songs)} songs · {len(ARTISTS)} artists · Afrobeats to K-pop, gospel to reggaeton</span>'
            f'<a class="btn wpb-cta" href="/upload.html">⬆ Upload your music free</a></div>'
            f'<h2>World picks on Olificec <a href="/artists.html">All artists</a></h2>'
            f'<div class="pcs">{"".join(pc(s) for s in picks)}</div>'
            + (f'<h2>Trending Now <small class="mut">(Olificec plays, 24 h)</small> <a href="/charts.html#trending-now">Charts</a></h2><div class="pcs">{"".join(pc(s) for s in trending_now(songs, 10))}</div>' if trending_now(songs) else "")
            + (f'<h2>Top Played on Olificec <a href="/charts.html#top-played">Top 20</a></h2><div class="pcs">{"".join(pc(s) for s in top_played(songs, 20))}</div>' if top_played(songs) else "")
            + f'<p class="mut small" style="margin:4px 0 0">Charts count plays on Olificec, not YouTube views.</p>'
            f'<p class="mut small" style="margin:8px 0 0">Independent or signed, any country, any genre: <a href="/upload.html">upload your song free</a> and get your own artist page. · <a href="/advertise.html">Advertise with us</a></p></section>'
            f'{news_box("world", "World music news", "card pad wnews", 8, link_artists=True)}{NCSS}<script src="/js/news-strip.js?v={AV}" defer></script>'
            f'<style>.wpb{{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin:0 0 12px;padding:14px;border-radius:14px;background:#141414;color:#fff}}'
            f'.wpb b{{font-size:18px;color:#f5c542;flex:1 1 100%}}.wpb span{{font-size:13px;color:#ddd;flex:1 1 200px}}.wpb .wpb-cta{{background:#f5c542;color:#141414;font-size:15px;padding:11px 16px}}</style><!--/PROMO-->')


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
<p class="hint">Have a music video instead? <a href="/upload-video.html">Upload your video free</a>.</p>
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


# ---------------- plays: all-time (Firestore counts of real plays on Olificec) and last 24 hours ----------------
def plays_history(songs):
    """Hourly snapshots of the all-time counts, so the last-24-hour change can be worked out without extra Firestore writes."""
    fp = P("data", "plays-history.json")
    try: h = json.load(open(fp, encoding="utf-8"))
    except Exception: h = {"snaps": []}
    now = datetime.now(timezone.utc); stamp = now.strftime("%Y-%m-%dT%H:%MZ")
    cur = {s["slug"]: s.get("plays", 0) for s in songs if s.get("plays")}
    snaps = h.get("snaps", [])
    if not snaps or snaps[-1]["t"] <= (now - timedelta(minutes=55)).strftime("%Y-%m-%dT%H:%MZ"):
        snaps.append({"t": stamp, "p": cur})
    cut = (now - timedelta(hours=49)).strftime("%Y-%m-%dT%H:%MZ")
    snaps = [x for x in snaps if x["t"] >= cut][-60:]
    day_ago = (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%MZ")
    base = next((x for x in reversed(snaps) if x["t"] <= day_ago), snaps[0] if snaps else {"p": {}})
    for s in songs: s["plays24"] = max(0, s.get("plays", 0) - base["p"].get(s["slug"], 0))
    body = json.dumps({"snaps": snaps}, separators=(",", ":"), sort_keys=True) + "\n"
    if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != body: open(fp, "w", encoding="utf-8").write(body)

def fmt_plays(n):
    return f"{n:,} Olificec play{'' if n == 1 else 's'}"

def trending_now(songs, n=20):
    return sorted([s for s in songs if s.get("plays24")], key=lambda s: (-s["plays24"], -s.get("plays", 0)))[:n]

def top_played(songs, n=20):
    return sorted([s for s in songs if s.get("plays")], key=lambda s: (-s["plays"], s["title"]))[:n]

def fans_also(s, songs, n=6):
    """What fans of this genre/region are playing on Olificec (last 24 h first, then all-time)."""
    mine = set(artists_of(s))
    pool = [x for x in songs if x["slug"] != s["slug"] and not (mine & set(artists_of(x))) and (x["genre"] == s["genre"] or x.get("region") == s.get("region"))]
    h = lambda x: hashlib.md5((s["slug"] + x["slug"]).encode()).hexdigest()  # stable per page: pages only change when songs are added
    return sorted(pool, key=lambda x: (x.get("rank", 999) > 400, h(x)))[:n]

def chart_rows(lst, key):
    return "".join(f'<li><span class="n">{i + 1}</span>{card(s)}<span class="pc24">{fmt_plays(s.get(key, 0)) if key == "plays" else f"+{s.get(key, 0):,} in 24 h"}</span></li>' for i, s in enumerate(lst))

def charts_page(songs):
    tn, tp = trending_now(songs), top_played(songs)
    ld = {"@context": "https://schema.org", "@graph": [{"@type": "CollectionPage", "@id": SITE + "/charts.html", "url": SITE + "/charts.html", "name": "Olificec Charts: Top Played and Trending Now"},
          {"@type": "ItemList", "name": "Top Played on Olificec", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/song/{s['slug']}.html", "name": f"{s['artist']} – {s['title']}"} for i, s in enumerate(tp)]}]}
    main = f'''<section class="card pad"><h1>Olificec Charts</h1><p class="mut" style="margin:0">Ranked by plays on Olificec only: each time someone presses play here, counted anonymously. These are Olificec plays, not YouTube views or sales.</p>{FREE_LINE}</section>
<section class="card pad" id="trending-now"><h2>Trending Now <small class="mut">(last 24 hours)</small></h2>{f'<ol class="tr ch">{chart_rows(tn, "plays24")}</ol>' if tn else '<p class="mut">Plays from the last 24 hours show here within the hour. Press play on any song to move it up.</p>'}</section>
<section class="card pad" id="top-played"><h2>Top Played <small class="mut">(all time, top 20)</small></h2>{f'<ol class="tr ch">{chart_rows(tp, "plays")}</ol>' if tp else '<p class="mut">No plays counted yet.</p>'}</section>
<section class="card pad"><h2>Naija Street-Pop</h2><p class="mut small" style="margin:0 0 8px">Leading, rising and veteran street-pop voices, with official songs from their own channels.</p><a class="btn g" href="/street-pop.html">Open the Street-Pop guide</a></section>
<section class="card pad cta"><h2>Get your song on the chart</h2>{FREE_LINE}<a class="btn" href="/upload.html">Upload your music free</a></section>'''
    return page("Olificec Charts: Top Played & Trending Now | Olificec", "The most-played songs on Olificec: all-time Top 20 and what is trending in the last 24 hours, counted from real plays on Olificec.",
                "/charts.html", "/artists.html", main, CSP, ld=[ld], extra=CHCSS, js=f'<script src="/js/plays.js?v={AV}" defer></script>\n')

CHCSS = '<style>.ch li{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.ch .sc{flex:1 1 220px}.pc24{font-size:12px;color:#8a8d91;white-space:nowrap}.plc{font-size:13px;color:#65676b;margin:2px 0 8px}</style>\n'

# ---------------- news strips (headlines only, link to the original source) ----------------
def news_items(name):
    try: return json.load(open(P("data", "news", name + ".json"), encoding="utf-8")).get("items", [])
    except Exception: return []

def news_yt(name):
    try: return [x for x in json.load(open(P("data", "news", name + ".json"), encoding="utf-8")).get("yt", []) if str(x.get("u", "")).startswith("https://www.youtube.com/")]
    except Exception: return []

def news_box(name, title, cls, max_n=6, link_artists=False):
    it = [x for x in news_items(name) if str(x.get("u", "")).startswith("https://")][:max_n]
    lis = "".join(f'<li><a href="{esc(x["u"])}" target="_blank" rel="noopener nofollow">{esc(x["t"])}</a><small>{esc(x.get("s", ""))} · {esc(x.get("d", "")[:10])}'
                  + (f' · <a class="na" href="/artist/{esc(x["a"])}.html">Artist page</a>' if link_artists and x.get("a") else "") + '</small></li>' for x in it)
    return (f'<section class="{cls}" data-news="/data/news/{name}.json" data-max="{max_n}"{"" if it else " hidden"}><h2>{title}</h2><ul class="nws">{lis}</ul>'
            f'<p class="mut small" style="margin:6px 0 0">Headlines link to the original publishers. Olificec does not copy their articles.</p></section>')

NCSS = ('<style>.nws{list-style:none;margin:0;padding:0}.nws li{padding:8px 0;border-bottom:1px solid rgba(128,128,128,.25)}.nws li>a{font-weight:600;line-height:1.3;display:block}'
        '.nws small{color:#8a8d91;font-size:12px}.nws .na{color:#d71920;font-weight:700}body.dk .nws li>a{color:#f1f1f1}body.dk .nws .na{color:#f5c542}</style>')

# ---------------- Olificec Videos (hosted only when the artist uploaded or owns the video) ----------------
def load_videos():
    try: vs = json.load(open(P("data", "olf-videos.json"), encoding="utf-8")).get("videos", [])
    except Exception as e: log("olf-videos", e); vs = []
    out = []
    for v in vs:
        if not (v.get("slug") and v.get("artist") and v.get("title") and str(v.get("file", "")).startswith("/media/videos/")): continue
        if not os.path.exists(P(v["file"].lstrip("/"))): log("video file missing, skipped:", v["file"]); continue
        out.append(dict(v))
    out.sort(key=lambda v: v.get("date", ""), reverse=True)
    return out

def vid_card(v):
    return (f'<a class="vc" href="/video/{v["slug"]}.html" aria-label="Watch {esc(v["title"])} by {esc(v["artist"])}"><span class="vp"><img src="{esc(v["poster"])}" alt="{esc(v["title"])}" width="144" height="256" loading="lazy" decoding="async">'
            f'<span class="vd">{int(v.get("duration", 0)) // 60}:{int(v.get("duration", 0)) % 60:02d}</span></span><b>{esc(v["title"])}</b><small>{esc(v["artist"])}</small></a>')

VCSS = ('<style>.vrow{display:-webkit-box;display:-webkit-flex;display:flex;gap:12px;overflow-x:auto;-webkit-overflow-scrolling:touch;padding:4px 0 8px}.vc{-webkit-flex:none;flex:none;width:144px;color:inherit;text-decoration:none}.vp{position:relative;display:block;border-radius:12px;overflow:hidden;background:#111;height:256px;aspect-ratio:9/16}@supports (aspect-ratio:1){.vp{height:auto}}@supports not (inset:0){.vc+.vc{margin-left:12px}}'
        '.vp img{width:100%;height:100%;object-fit:cover;display:block}.vd{position:absolute;right:6px;bottom:6px;background:rgba(0,0,0,.75);color:#fff;font-size:11px;padding:1px 6px;border-radius:6px}'
        '.vc b{display:block;font-size:13px;margin-top:6px;line-height:1.25;word-wrap:break-word;word-break:break-word;overflow-wrap:anywhere}.vc small{color:#8a8d91;font-size:12px}.ovp{background:#000;border-radius:14px;overflow:hidden;max-width:420px;margin:8px auto}'
        '.ovp video{display:block;width:100%;height:auto;max-height:78vh;background:#000}</style>\n')

def video_page(v, vids):
    path = f"/video/{v['slug']}.html"; url = SITE + path
    title = f"{v['artist']} – {v['title']} (video) | Olificec"
    a_sl = slugify(artists_of(v)[0])
    obj = {"@type": "VideoObject", "@id": url + "#video", "name": f"{v['artist']} – {v['title']}", "description": v.get("desc", ""), "thumbnailUrl": SITE + v["poster"],
           "uploadDate": v.get("date", TODAY), "contentUrl": SITE + v["file"], "embedUrl": url, "duration": f"PT{int(v.get('duration', 0))}S",
           "publisher": {"@id": SITE + "/#org"}, "creator": {"@type": "MusicGroup", "name": v["artist"], "url": f"{SITE}/artist/{a_sl}.html"}}
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
              {"@type": "ListItem", "position": 2, "name": "Olificec Videos", "item": SITE + "/videos.html"}, {"@type": "ListItem", "position": 3, "name": v["title"], "item": url}]}
    more = [x for x in vids if x["slug"] != v["slug"]][:8]
    song = f'<a class="btn g" href="/song/{v["song"]}.html">Play the full song</a>' if v.get("song") else ""
    main = f'''<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/videos.html">Olificec Videos</a> › <span>{esc(v["title"])}</span></nav>
<article class="card pad song-pg"><h1>{esc(v["artist"])} – {esc(v["title"])}</h1>
<p class="byl">By <a href="/artist/{a_sl}.html">{esc(v["artist"])}</a> · <span class="bdg o">Hosted by Olificec</span></p>
<div class="ovp"><video controls playsinline preload="none" poster="{esc(v["poster"])}" width="{v.get("width", 480)}" height="{v.get("height", 854)}" src="{esc(v["file"])}" data-slug="{v["slug"]}"></video></div>
<p class="desc">{esc(v.get("desc", ""))}</p>
<div class="acts2">{song}<a class="btn g" href="/artist/{a_sl}.html">{esc(v["artist"])} – artist page</a></div>
{share({"slug": v["slug"], "artist": v["artist"], "title": v["title"]}).replace("/song/", "/video/")}
<p class="mut small">This video was uploaded by the artist, who owns it. Rights issue? <a href="/dmca.html">Copyright &amp; takedown</a>.</p></article>
{f'<section class="card pad"><h2>More Olificec Videos</h2><div class="vrow">{"".join(vid_card(x) for x in more)}</div></section>' if more else ""}
<section class="card pad cta"><h2>Got a music video?</h2>{FREE_LINE}<a class="btn" href="/upload-video.html">Upload your video free</a></section>'''
    return page(title, f"Watch {v['title']} by {v['artist']} free on Olificec Videos. {v.get('desc', '')}"[:300], path, "/artists.html", main, CSP,
                og=SITE + v["poster"], ld=[{"@context": "https://schema.org", "@graph": [obj, crumbs]}], extra=VCSS, js=f'<script src="/js/song.js?v={V}" defer></script>\n')

def videos_page(vids):
    ld = {"@context": "https://schema.org", "@graph": [{"@type": "CollectionPage", "@id": SITE + "/videos.html", "url": SITE + "/videos.html", "name": "Olificec Videos", "isPartOf": {"@id": SITE + "/#site"}},
          {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/video/{v['slug']}.html", "name": f"{v['artist']} – {v['title']}"} for i, v in enumerate(vids)]}]}
    main = f'''<section class="card pad"><h1>Olificec Videos</h1>
<p class="mut" style="margin:0 0 6px">Music videos and clips hosted by Olificec for the artists who made them. Every video here was uploaded by its artist; we never copy videos from other sites.</p>
{FREE_LINE}<a class="btn" href="/upload-video.html">⬆ Upload your video free</a></section>
<section class="card pad"><h2>Latest videos <small class="mut">({len(vids)})</small></h2>{f'<div class="vrow" style="flex-wrap:wrap">{"".join(vid_card(v) for v in vids)}</div>' if vids else '<p class="mut">No videos yet. Be the first: upload yours free.</p>'}</section>
<section class="card pad"><h2>Official music videos</h2><p class="mut">Thousands more official videos from artists around the world play on their song pages through the artists' own YouTube channels.</p><a class="btn g" href="/artists.html">Browse all artists</a></section>'''
    return page("Olificec Videos: Watch & Upload Music Videos Free | Olificec", "Watch music videos hosted by Olificec for independent artists, and upload your own music video free. Free promotion for every artist worldwide.",
                "/videos.html", "/artists.html", main, CSP, ld=[ld], extra=VCSS)

def upload_video_page():
    main = f"""<section class="card pad"><h1>Upload your video free</h1>
<p class="mut" style="margin:0">Got a music video, performance or clip of your own song? Send it to Olificec and we put it on Olificec Videos and your artist page.</p>
{FREE_LINE}
<p class="mut small" style="margin:0">Only send videos you made or own. We never host videos copied from other artists or sites.</p></section>
<section class="card pad"><form class="frm" id="up" novalidate>
<label for="uLink">Link to your video file or official video</label>
<input id="uLink" type="url" required maxlength="500" placeholder="https://drive.google.com/… or youtube.com/…" inputmode="url" autocomplete="off">
<p class="hint">Best: an MP4 on Google Drive shared "Anyone with the link" (we host it for you, up to 1 minute 30 for now), or your own YouTube video. Archive.org works too.</p>
<p class="hint" id="uDetect" aria-live="polite"></p>
<label for="uArtist">Artist name</label><input id="uArtist" required maxlength="80" autocomplete="off">
<label for="uTitle">Video title</label><input id="uTitle" required maxlength="120" autocomplete="off">
<input type="hidden" id="uGenre" value="Video">
<label for="uCover">Thumbnail picture (required)</label>
<input id="uCover" type="file" accept="image/jpeg,image/png,image/webp">
<div class="prev" id="uPrev" hidden><img id="uPrevImg" alt="Thumbnail preview" width="96" height="96"><span class="mut small" id="uPrevTx"></span></div>
<label for="uDesc">Short description (optional)</label><textarea id="uDesc" rows="3" maxlength="600" placeholder="Song, director, location…"></textarea>
<label for="uContact">Your email or WhatsApp (private, only Olificec sees it)</label><input id="uContact" required maxlength="120" autocomplete="email">
<input class="hp" id="uWeb" tabindex="-1" autocomplete="off" aria-hidden="true">
<input type="checkbox" id="uDl" hidden>
<label class="ck"><input type="checkbox" id="uRights" required> I made this video or own the rights to it and to the music in it.</label>
<label class="ck"><input type="checkbox" id="uTerms" required> I agree to the upload terms on the <a href="/upload.html">upload page</a>, including Olificec branding.</label>
{FREE_LINE}
<button class="btn" type="submit" id="uSend" style="margin-top:8px">Send my video for review</button>
<div id="uMsg" class="msg" hidden role="status"></div>
</form></section>
<section class="card pad"><p>Uploading a song instead? <a href="/upload.html">Upload your music free</a> · <a href="/videos.html">Olificec Videos</a></p></section>"""
    return page("Upload Your Music Video Free | Olificec Videos", "Upload your own music video or clip to Olificec Videos for free promotion worldwide. Only videos you made or own.",
                "/upload-video.html", "/upload.html", main, form_csp(), js=f'<script src="/js/olf-link.js?v={V}" defer></script>\n<script src="/js/upload.js?v={V}" defer></script>\n')

def write_videos(vids):
    os.makedirs(P("video"), exist_ok=True); keep = set()
    for v in vids:
        n = v["slug"] + ".html"; keep.add(n); h = video_page(v, vids); fp = P("video", n)
        if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != h: open(fp, "w", encoding="utf-8").write(h)
    for f in os.listdir(P("video")):
        if f.endswith(".html") and f not in keep: os.remove(P("video", f))
    open(P("videos.html"), "w", encoding="utf-8").write(videos_page(vids))
    open(P("upload-video.html"), "w", encoding="utf-8").write(upload_video_page())


# ---------------- featured artists: "(feat. X)" credits in song titles ----------------
FEAT_RX = re.compile(r"[\(\[\{]\s*(?:feat\.?|ft\.?|featuring|with)\s+([^\)\]\}]+)[\)\]\}]", re.I)
EMOJI_RX = re.compile("[\U0001F000-\U0001FFFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3\U000E0000-\U000E007F]+")
FKA_RX = re.compile(r"\s*[\{\(\[]?\s*\b(?:fka|f\.k\.a\.?|aka|a\.k\.a\.?|formerly)\b\s*[\}\)\]]?.*$", re.I)
FEAT_JUNK_RX = re.compile(r"\b(song|songs|video|vid[eé]o|official|officiel|oficial|clip|audio|lyrics?|visuali[sz]er|remix|version|live|prod|produced|mix|edit|instrumental|"
                          r"cover|medley|album|ep|mp3|download|new|latest|hd|4k|deluxe|edition|dance|skiza|\d{4})\b", re.I)
# names that are another act's old name, a channel name, or a song title stuck to a name
FEAT_ALIAS = {"bnxn": "BNXN", "buju": "BNXN", "blacksherifmusic": "Black Sherif", "sarkodie-balance": "Sarkodie", "yemi-alade-dance": "Yemi Alade",
              "mant": "Man T", "tony-x": "Tony X", "x-fanicko-dessiguimanzanbera": "Fanicko"}
FEAT_DROP = {"jemax-goddy-zambia", "k-roll-belle-oh", "markmuday-life-goes-on", "jah-prayzah-haubvire", "nyasha-david-kunge-ngirozi", "air-force-one",
             "david-sing-follow-you", "ulrich-jordan-youroukou", "nkosazana-daughter", "auwal-deluxe-edition"}
FEAT_KEEP = {"mellow-and-sleazy", "major-league-djz", "gente-de-zona", "adunni-and-nefretiti"}  # acts whose name has "&"/"and" in it

def clean_feat(n):
    n = EMOJI_RX.sub(" ", n); n = FKA_RX.sub("", n)
    n = re.sub(r"[\u2018\u2019]", "'", n).replace("\u2026", "...")
    return re.sub(r"\s+", " ", n).strip(" .,-_|/:;*'\"")

def feat_junk(n):
    s = slugify(n)
    if s in FEAT_DROP or len(s) < 2 or len(n) > 32 or len(n.split()) > 4: return True
    if FEAT_JUNK_RX.search(n) or re.search(r"[!?#@\"“”|_…]|\.\.\.|\s[-‐]\s", n): return True
    return not re.search(r"[A-Za-z\u00C0-\u024F]", n)

def split_feat(raw):
    parts = re.split(r"\s*(?:,|&|\band\b|\s[xX]\s|\+|/|\bet\b)\s*", EMOJI_RX.sub(" ", raw))
    out, i = [], 0
    while i < len(parts):
        p = parts[i]
        if i + 1 < len(parts) and slugify(f"{p} and {parts[i + 1]}") in FEAT_KEEP:
            p = f"{p} & {parts[i + 1]}"; i += 1
        out.append(p); i += 1
    return out

def assign_feats(songs):
    """s['feat'] = cleaned display names of the featured artists, merged with main artists of the same name (compact slug)."""
    main = {}
    for s in songs:
        for a in artists_of(s): main.setdefault(slugify(a).replace("-", ""), a)
    raw = {}
    for s in songs:
        s["feat"] = []
        m = FEAT_RX.search(s.get("title", ""))
        if not m: continue
        names = []
        for p in split_feat(m.group(1)):
            c = clean_feat(p)
            if not c: continue
            c = FEAT_ALIAS.get(slugify(c), c)
            if feat_junk(c): continue
            names.append(c)
        s["_feat_raw"] = names
        for c in names: raw.setdefault(slugify(c).replace("-", ""), []).append(c)
    best = {}
    for k, vs in raw.items():
        if k in main: best[k] = main[k]; continue
        cnt = {}
        for v in vs: cnt[v] = cnt.get(v, 0) + 1
        best[k] = sorted(cnt, key=lambda v: (v.isupper(), -cnt[v], v))[0]  # mixed case before ALL CAPS, then most used
    for s in songs:
        mine = {slugify(a).replace("-", "") for a in artists_of(s)}
        seen = set()
        for c in s.pop("_feat_raw", []):
            k = slugify(c).replace("-", "")
            if k in mine or k in seen: continue
            seen.add(k); s["feat"].append(best[k])
    return songs

def byline(s):
    h = ", ".join(f'<a href="/artist/{slugify(a)}.html">{esc(a)}</a>' for a in artists_of(s))
    if s.get("feat"): h += " feat. " + ", ".join(f'<a href="/artist/{slugify(a)}.html">{esc(a)}</a>' for a in s["feat"])
    return h


# ---------------- Wikidata profiles (CC0), cached in data/artist-wikidata.json ----------------
WD_UA = {"User-Agent": "OlificecCatalog/1.1 (https://olificec.dpdns.org; ogmakeway@gmail.com)"}
WD_API = "https://www.wikidata.org/w/api.php"
WD_MAX = int(os.environ.get("OLF_WD_MAX", "40"))          # new lookups per rebuild (keeps the 10-minute job short)
WD_BUDGET = float(os.environ.get("OLF_WD_BUDGET", "150"))  # seconds of lookups per rebuild
WD_THREADS = int(os.environ.get("OLF_WD_THREADS", "2"))
WD_RETRY_DAYS = 60                                          # names with no/ambiguous match are checked again after this
MUSIC_OCC = {"Q177220", "Q639669", "Q2252262", "Q130857", "Q183945", "Q753110", "Q488205", "Q36834", "Q855091", "Q386854", "Q1259917", "Q158852",
             "Q1198887", "Q2865819", "Q584301", "Q1415090", "Q806349", "Q1075651", "Q3089940", "Q12800682", "Q15981151", "Q55960555", "Q1643514"}
MUSIC_GROUP = {"Q215380", "Q5741069", "Q9212979", "Q2088357", "Q281643", "Q641066", "Q216337", "Q56816954", "Q105815710", "Q1400264", "Q4438121", "Q1062300"}
WD_LINKS = [("Website", "P856", "{}"), ("Spotify", "P1902", "https://open.spotify.com/artist/{}"), ("Instagram", "P2003", "https://www.instagram.com/{}/"),
            ("Audiomack", "P13527", "https://audiomack.com/{}"), ("SoundCloud", "P3040", "https://soundcloud.com/{}"),
            ("MusicBrainz", "P434", "https://musicbrainz.org/artist/{}"), ("YouTube", "P2397", "https://www.youtube.com/channel/{}")]
_EA = ["Q114", "Q924", "Q1036", "Q1037", "Q115", "Q967", "Q958", "Q1045", "Q974", "Q1049"]
_FR = ["Q1008", "Q1009", "Q974", "Q971", "Q1041", "Q912", "Q962", "Q945", "Q1000", "Q965", "Q1006", "Q142", "Q31", "Q1032", "Q657", "Q1019", "Q262", "Q1028", "Q948", "Q929"]
_AF = _EA + _FR + ["Q1033", "Q117", "Q258", "Q953", "Q954", "Q1020", "Q916", "Q1029", "Q1044", "Q1014", "Q963", "Q1030", "Q1039", "Q1005", "Q1025", "Q79", "Q1016"]
REGION_QIDS = {"Naija": {"Q1033"}, "Ghana": {"Q117"}, "South Africa": {"Q258"}, "East Africa": set(_EA), "Francophone Africa": set(_FR),
               "Africa": set(_AF), "USA": {"Q30"}, "UK": {"Q145"}}
LIC_OK = re.compile(r"^(CC0|CC[ -]?zero|Public domain|PD\b|PD-|CC BY(-SA)?( [0-9.]+)?( [a-z-]+)?$)", re.I)

WD_DEADLINE = [0.0]  # wall-clock end of this rebuild's lookups (0 = none)
def wd_get(params, timeout=15):
    import time as _t, urllib.error
    u = WD_API + "?" + urllib.parse.urlencode(dict(params, format="json", maxlag="20"))  # read-only: tolerate the query-service lag
    for i in range(3):
        if WD_DEADLINE[0] and _t.time() > WD_DEADLINE[0]: raise RuntimeError("lookup time budget used")
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=WD_UA), timeout=timeout) as r:
                d = json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or i == 2: raise
            _t.sleep(min(int(e.headers.get("Retry-After") or 5), 15) + 2 * i); continue
        if "error" in d and d["error"].get("code") == "maxlag" and i < 2:  # Wikidata servers busy: wait as asked
            _t.sleep(5 + 3 * i); continue
        break
    if "error" in d: raise RuntimeError(d["error"].get("code", "wd error"))
    return d

def _claims(e, p):
    out = []
    for c in e.get("claims", {}).get(p, []):
        if c.get("rank") == "deprecated": continue
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(v, dict): v = v.get("id") or v.get("time")
        if v: out.append(v)
    return out

def _norm_name(s):
    return slugify(s).replace("-", "")

def is_music_act(e):
    """A clearly musical act: Spotify or MusicBrainz artist ID, or a genre on a musician/music group."""
    if _claims(e, "P1902") or _claims(e, "P434"): return True
    if not _claims(e, "P136"): return False
    return bool(set(_claims(e, "P106")) & MUSIC_OCC or set(_claims(e, "P31")) & MUSIC_GROUP)

def commons_ok(file_name):
    """Commons photo with CC0, CC BY, CC BY-SA or public-domain licence only: (thumb url, credit) or (None, None)."""
    u = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=440&titles="
         + urllib.parse.quote("File:" + file_name))
    try:
        if WD_DEADLINE[0] and __import__("time").time() > WD_DEADLINE[0]: raise RuntimeError("lookup time budget used")
        d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=WD_UA), timeout=15).read())
        ii = next(iter(d["query"]["pages"].values()))["imageinfo"][0]; md = ii.get("extmetadata", {})
        lic = re.sub(r"<[^>]+>", "", md.get("LicenseShortName", {}).get("value") or "").strip()
        if not photo_licence_ok(lic): return None, None
        author = re.sub(r"<[^>]+>", "", md.get("Artist", {}).get("value") or "Unknown").strip()[:120] or "Unknown"
        return (ii.get("thumburl") or ii["url"]).split("?")[0], {"author": author, "license": lic, "license_url": md.get("LicenseUrl", {}).get("value", ""),
                                                             "source": ii.get("descriptionurl", ""), "via": "Wikimedia Commons"}
    except Exception as e:
        log("commons", file_name, e); return "ERR", None

def photo_licence_ok(lic):
    lic = (lic or "").strip()
    return bool(LIC_OK.match(lic)) and not re.search(r"\bNC\b|\bND\b|fair use|non-free", lic, re.I)

def photo_ok(url, credit):
    if not url: return False
    if url.startswith("/images/"): return True  # Olificec's own photos (Temi Mills)
    if not re.match(r"https://(upload|thumb)\.wikimedia\.org/", url): return False
    return photo_licence_ok((credit or {}).get("license"))

def start_year(v):
    """'2011-01-01T00:00:00Z', '+2011-00-00T00:00:00Z' or the older 'Fri 2010-12-31 7:00 PM EST (UTC-05:00)' -> 2011."""
    v = str(v or "")
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", v)
    if not m: return ""
    y = int(m.group(1))
    if "PM" in v and m.group(2) == "12" and m.group(3) == "31": y += 1  # UTC midnight shown in US time
    return str(y)

def wd_lookup(name, regions):
    """One name -> cache entry. Accepts only a single clearly musical exact-name match."""
    now = TODAY
    d = wd_get({"action": "wbsearchentities", "search": name, "language": "en", "uselang": "en", "type": "item", "limit": "50"})
    key = _norm_name(name)
    cands = [x["id"] for x in d.get("search", []) if _norm_name(x.get("match", {}).get("text", "")) == key or _norm_name(x.get("label", "")) == key]
    if not cands: return {"name": name, "status": "none", "checked": now}
    ents = wd_get({"action": "wbgetentities", "ids": "|".join(cands[:50]), "props": "claims|labels|descriptions|aliases|sitelinks", "languages": "en"})["entities"]
    acts = [e for e in ents.values() if is_music_act(e)]
    if len(acts) > 1: return {"name": name, "status": "ambiguous", "checked": now, "candidates": [e["id"] for e in acts][:6]}
    if not acts: return {"name": name, "status": "none", "checked": now}
    e = acts[0]; qid = e["id"]
    countries = _claims(e, "P27") + _claims(e, "P495")
    allowed = set().union(*[REGION_QIDS.get(r, set()) for r in regions]) if regions else set()
    famous = len(e.get("sitelinks", {})) >= 15
    if allowed and countries and not (set(countries) & allowed) and not (set(regions) - set(REGION_QIDS)) and not famous:
        return {"name": name, "status": "mismatch", "checked": now, "qid": qid}  # lesser-known namesake from another country
    ended = [str(v)[1:5] for v in _claims(e, "P570") + _claims(e, "P576")]
    if any(y.isdigit() and int(y) < 1990 for y in ended) and not famous:
        return {"name": name, "status": "mismatch", "checked": now, "qid": qid}  # died or split up long before these songs
    refs = list(dict.fromkeys(_claims(e, "P19")[:1] + countries[:3] + _claims(e, "P136")[:4] + _claims(e, "P264")[:3]))
    lab = {}
    if refs:
        for k, v in wd_get({"action": "wbgetentities", "ids": "|".join(refs), "props": "labels", "languages": "en"})["entities"].items():
            lab[k] = v.get("labels", {}).get("en", {}).get("value", "")
    L = lambda ids: [lab[i] for i in ids if lab.get(i)]
    bn = _claims(e, "P1477"); bn = bn[0].get("text") if bn and isinstance(bn[0], dict) else ""
    facts = {"birth_name": bn, "birthplace": (L(_claims(e, "P19")[:1]) or [""])[0], "countries": L(list(dict.fromkeys(countries))[:3]),
             "start": start_year((_claims(e, "P2031") + _claims(e, "P571") + [""])[0]), "genres": L(_claims(e, "P136")[:4]), "labels": L(_claims(e, "P264")[:3])}
    facts = {k: v for k, v in facts.items() if v}
    links = {}
    for k, p, fmt in WD_LINKS:
        v = _claims(e, p)
        if v and isinstance(v[0], str):
            u = fmt.format(v[0].strip())
            if u.startswith("https://"): links[k] = u
    out = {"name": name, "status": "match", "checked": now, "qid": qid, "label": e.get("labels", {}).get("en", {}).get("value", name),
           "desc": e.get("descriptions", {}).get("en", {}).get("value", ""), "facts": facts, "links": links,
           "aliases": sorted({x["value"] for x in e.get("aliases", {}).get("en", []) if 2 < len(x["value"]) <= 40})[:8]}
    img = _claims(e, "P18")
    if img and isinstance(img[0], str):
        set_photo(out, img[0])
    return out

def set_photo(entry, file_name):
    ph, cr = commons_ok(file_name)
    entry.pop("photo_pending", None)
    if ph == "ERR": entry["photo_pending"] = file_name  # Commons busy: try again next rebuild
    elif ph: entry["photo"], entry["photo_credit"] = ph, cr; entry.pop("photo_rejected", None)
    else: entry["photo_rejected"] = file_name[:120]  # not CC0 / CC BY / CC BY-SA / public domain

def load_wd():
    try: return json.load(open(P("data", "artist-wikidata.json"), encoding="utf-8"))
    except Exception: return {}

def save_wd(cache):
    body = json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True) + "\n"
    fp = P("data", "artist-wikidata.json")
    if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != body: open(fp, "w", encoding="utf-8").write(body)

def wd_refresh(arts, info, cache, max_n=None, budget=None):
    """Look up a limited batch of artists that have no Wikidata profile yet (featured artists first)."""
    import time as _t
    from concurrent.futures import ThreadPoolExecutor
    max_n = WD_MAX if max_n is None else max_n; budget = WD_BUDGET if budget is None else budget
    retry = (datetime.now(timezone.utc) - timedelta(days=WD_RETRY_DAYS)).strftime("%Y-%m-%d")
    todo = []
    for sl, a in arts.items():
        meta = info.get(a["name"]) or info.get(sl) or {}
        if meta.get("wikidata") or sl == "temi-mills": continue
        c = cache.get(sl)
        if c and (c.get("status") == "match" or (c.get("status") in ("none", "ambiguous", "mismatch") and c.get("checked", "") > retry)): continue
        todo.append(a)
    todo.sort(key=lambda a: (bool(a["songs"]), -len(a["songs"]) - len(a.get("feat", [])), a["name"]))
    todo = todo[:max_n]
    t0 = _t.time(); done = 0; WD_DEADLINE[0] = t0 + budget
    def one(a):
        if _t.time() - t0 > budget: return None
        regs = sorted({s.get("region", "") for s in a["songs"] + a.get("feat", []) if s.get("region")})
        try: return a["slug"], wd_lookup(a["name"], regs)
        except Exception as e:
            log("wikidata", a["name"], e); return None
    with ThreadPoolExecutor(max_workers=max(1, WD_THREADS)) as ex:
        for r in ex.map(one, todo):
            if r: cache[r[0]] = r[1]; done += 1
    for sl, c in list(cache.items()):  # photos Commons could not answer last time
        if c.get("photo_pending") and _t.time() - t0 < budget: set_photo(c, c["photo_pending"])
    WD_DEADLINE[0] = 0.0
    log(f"wikidata lookups: {done} of {len(todo)} queued")
    return done

def wd_bio(a, wd):
    """Bio from Wikidata facts (CC0) plus the artist's songs on Olificec. No text is copied from anywhere else."""
    f = wd.get("facts") or {}; name = a["name"]
    who = re.sub(r"\s*\([^)]*\)", "", wd.get("desc") or "").strip().rstrip(".")
    s = name + (f" (born {f['birth_name']})" if f.get("birth_name") and _norm_name(f["birth_name"]) != _norm_name(name) else "")
    s += f" is {('an ' if who[:1].lower() in 'aeiou' else 'a ') + who}" if who else (" is a musician" if not f.get("countries") else f" is a musician from {f['countries'][0]}")
    if f.get("birthplace") and f["birthplace"].lower() not in who.lower(): s += f", born in {f['birthplace']}"
    s += "."
    if f.get("start"): s += f" Active since {f['start']}."
    gs = [g for g in f.get("genres", []) if len(g) < 30][:3]
    if gs: s += " Genres: " + ", ".join(gs) + "."
    if f.get("labels"): s += " Labels: " + ", ".join(f["labels"][:3]) + "."
    return (s + " " + songs_line(a)).strip()[:700]

def songs_line(a):
    parts = []
    if a["songs"]: parts.append("Songs on Olificec: " + ", ".join(s["title"] for s in a["songs"][:3]) + ".")
    if a.get("feat"):
        parts.append(f"Featured on " + ", ".join(f'{FEAT_RX.sub("", s["title"]).strip()} ({artists_of(s)[0]})' for s in a["feat"][:3]) + ".")
    return " ".join(parts)


# ---------------- artist profile pages ----------------
AV = "2"
def load_info():
    try: return json.load(open(P("data", "artist-info.json"), encoding="utf-8"))
    except Exception as e: log("artist-info", e); return {}

def own_channel(name, ch):
    n = slugify(name).replace("-", ""); c = slugify(ch).replace("-", "")
    return bool(n) and (n in c or (c.endswith("vevo") and c[:-4] and c[:-4] in n))

def build_artists(songs):
    info = load_info(); arts = {}
    new = lambda sl, a: {"slug": sl, "name": a, "songs": [], "feat": [], "links": {}, "channels": {}}
    for s in TRENDING:  # already in chart order, so each artist's list is "Popular" order
        for a in artists_of(s):
            sl = slugify(a)
            arts.setdefault(sl, new(sl, a))["songs"].append(s)
    for s in TRENDING:  # featured credits from "(feat. X)" in titles
        for a in s.get("feat", []):
            sl = slugify(a)
            if not sl: continue
            x = arts.setdefault(sl, new(sl, a))
            if s not in x["feat"] and s not in x["songs"]: x["feat"].append(s)
    for v in VIDEOS:
        for a in artists_of(v):
            sl = slugify(a)
            arts.setdefault(sl, new(sl, a)).setdefault("videos", []).append(v)
    global WD
    WD = load_wd()
    try: wd_refresh(arts, info, WD)
    except Exception as e: log("wikidata refresh", e)
    save_wd(WD)
    for sl, x in arts.items():
        x.setdefault("videos", [])
        meta = info.get(x["name"]) or info.get(sl) or {}
        wd = WD.get(sl) if (WD.get(sl) or {}).get("status") == "match" else {}
        x["bio"] = meta.get("bio", "")
        x["bio_src"] = "wikidata" if meta.get("auto") and meta.get("wikidata") else ("hand" if x["bio"] and not meta.get("auto") else "")
        if meta.get("auto") and not meta.get("wikidata"): x["bio"] = ""
        x["photo"] = meta.get("photo", ""); x["photo_credit"] = meta.get("photo_credit") or {}
        if not photo_ok(x["photo"], x["photo_credit"]) : x["photo"], x["photo_credit"] = "", {}
        if not x["photo"] and wd.get("photo") and photo_ok(wd["photo"], wd.get("photo_credit")):
            x["photo"], x["photo_credit"] = wd["photo"], wd["photo_credit"]
        x["facts"] = meta.get("facts") or wd.get("facts") or {}
        x["wikidata"] = meta.get("wikidata", "") or (("https://www.wikidata.org/wiki/" + wd["qid"]) if wd else "")
        x["links"].update(meta.get("links") or {})
        for k, u in (wd.get("links") or {}).items(): x["links"].setdefault(k, u)
        for s in x["songs"]:
            if s.get("origin") == "olificec":
                for k, v in (s.get("links") or {}).items(): x["links"].setdefault(k, v)
            cu, ch = s.get("channel_url", ""), s.get("channel", "")
            if cu.startswith("https://www.youtube.com/") and ch and not ch.endswith(" - Topic"):
                x["channels"][cu] = (ch, own_channel(x["name"], ch))
        own = [u for u, (ch, o) in x["channels"].items() if o]
        if own: x["links"].setdefault("YouTube", own[0])
        x["genres"] = sorted({s["genre"] for s in x["songs"]} | {v.get("genre", "") for v in x["videos"] if v.get("genre")}) or sorted({s["genre"] for s in x["feat"]}) or ["Music"]
        x["regions"] = sorted({s.get("region", "") for s in x["songs"] if s.get("region")})
        if not x["bio"] and wd:
            x["bio"] = wd_bio(x, wd); x["bio_src"] = "wikidata"
        elif x["bio"] and x["feat"] and "Featured on" not in x["bio"] and x["bio_src"] == "wikidata":
            x["bio"] = (x["bio"] + " " + songs_line({"songs": [], "feat": x["feat"]})).strip()
        if not x["bio"]:  # no Wikidata profile: only what Olificec itself shows (no guessed country or background)
            if any(s.get("origin") == "open" for s in x["songs"]):
                lic = sorted({s.get("license", "") for s in x["songs"] if s.get("license")})
                x["bio"] = f"{x['name']} shares music under an open licence ({', '.join(lic)}). Free to play and download on Olificec. " + songs_line(x)
            else:
                x["bio"] = songs_line(x) or f"{x['name']} on Olificec."
            x["bio_src"] = "songs"
        x["updated"] = max([(s.get("updated") or TODAY) for s in x["songs"] + x["feat"]] + [v.get("date", TODAY) for v in x["videos"]] or [TODAY])
    return arts

def initials(n):
    w = [p for p in re.split(r"[\s.\-]+", n) if p and p[0].isalnum()]
    return ("".join(p[0] for p in w[:2]) or n[:1]).upper()

def ap_row(i, s):
    k = s["kind"]
    data = f'data-kind="{k}" data-slug="{s["slug"]}" data-t="{esc(s["title"])}" data-a="{esc(s["artist"])}" data-c="{esc(s.get("cover") or "")}"'
    data += f' data-src="{esc(s["src"] if k == "audio" else embed_url(k, s["src"]))}"' if not s.get("audio") else f' data-src="{esc(embed_url(s["audio"]["kind"], s["audio"]["src"]))}"'
    if s.get("audio"): data = data.replace(f'data-kind="{k}"', f'data-kind="{s["audio"]["kind"]}"', 1)
    sub = " · ".join(str(v) for v in (s.get("year"), s["genre"], f'{s.get("plays", 0):,} plays' if s.get("plays") else "", s.get("license", "")) if v)
    menu = f'<a href="/song/{s["slug"]}.html">Open song page</a>'
    if s.get("download") and s.get("origin") == "open":
        menu += (f'<a href="{esc(s["download"])}" download rel="noopener" data-dl="{s["slug"]}">⬇ Download (free, {esc(s["license"])})</a>'
                 f'<a href="{esc(s["license_url"])}" target="_blank" rel="license noopener">Licence: {esc(s["license"])}</a><a href="{esc(s["source_url"])}" target="_blank" rel="noopener">Source: {esc(s["source_name"])}</a>')
    elif s.get("download"):
        menu += f'<a href="{esc(s["download"])}" download="{esc(dl_name(s))}" data-dl="{s["slug"]}">⬇ Download MP3 (free)</a>'
    elif s.get("origin") == "curated":
        menu += f'<a href="{esc(open_url(s))}" target="_blank" rel="noopener">Stream / download on official site</a>'
    menu += f'<button type="button" class="ap-shs" data-url="{SITE}/song/{s["slug"]}.html" data-title="{esc(s["artist"])} – {esc(s["title"])}">Share song</button>'
    return (f'<li><span class="n">{i}</span><button type="button" class="ap-t" {data} aria-label="Play {esc(s["title"])} by {esc(s["artist"])}">'
            f'{thumb(s, 52, i > 6)}<span class="ap-tx"><b>{esc(s["title"])}</b><small>{esc(sub)}{" · " + badge1(s) if s.get("download") else ""}</small></span></button>'
            f'<details class="ap-m"><summary aria-label="More options for {esc(s["title"])}">⋮</summary><div class="ap-md">{menu}</div></details></li>')

def facts_html(a):
    """Profile facts from Wikidata (CC0) and the photo credit (Wikimedia Commons, free licence)."""
    f = a.get("facts") or {}; rows = []
    if f.get("birth_name") and slugify(f["birth_name"]) != a["slug"]: rows.append(("Real name", f["birth_name"]))
    if f.get("birthplace") or f.get("countries"): rows.append(("From", ", ".join(x for x in [f.get("birthplace")] + (f.get("countries") or [])[:1] if x)))
    if start_year(f.get("start")) or str(f.get("start", ""))[:4].isdigit(): rows.append(("Active since", start_year(f.get("start")) or str(f["start"])[:4]))
    if f.get("genres"): rows.append(("Genres", ", ".join(f["genres"][:4])))
    if f.get("labels"): rows.append(("Labels", ", ".join(f["labels"][:4])))
    out = ""
    if rows:
        out += '<dl class="ap-facts">' + "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in rows) + "</dl>"
    src = []
    if a.get("wikidata"): src.append(f'Facts: <a href="{esc(a["wikidata"])}" target="_blank" rel="noopener">Wikidata</a> (CC0)')
    c = a.get("photo_credit") or {}
    if a.get("photo") and c:
        lic = f'<a href="{esc(c.get("license_url"))}" target="_blank" rel="noopener license">{esc(c.get("license"))}</a>' if c.get("license_url") else esc(c.get("license"))
        src.append(f'Photo: {esc(c.get("author"))}, {lic}, via <a href="{esc(c.get("source"))}" target="_blank" rel="noopener">Wikimedia Commons</a>')
    if src: out += '<p class="ap-note ap-cred">' + " · ".join(src) + "</p>"
    return out

FCSS = '<style>.ap-facts{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin:10px 0;font-size:14px}.ap-facts dt{color:#a0a3a8}.ap-facts dd{margin:0}.ap-cred{font-size:12px}.ap-cred a{color:#f5c542}.mp-v iframe[src*="audiomack.com"]{aspect-ratio:auto;height:252px;max-height:none}.mp-v iframe[src*="soundcloud.com"]{aspect-ratio:auto;height:166px}</style>\n'

def artist_page(a, arts):
    path = f"/artist/{a['slug']}.html"; url = SITE + path
    songs = a["songs"]; n = len(songs); feat = a.get("feat", []); nf = len(feat)
    if not songs and not a["videos"] and not feat: return ""
    titles = ", ".join(FEAT_RX.sub("", s["title"]).strip() for s in (songs or feat)[:3])
    title = f"{a['name']} – Songs, Videos & Bio | Olificec"
    if a["slug"] == "temi-mills": title = "Temi Mills (TemiMills) – Songs, Videos & Bio | Olificec Music"
    meta = (f"{a['name']}: play {n} official song{'s' if n != 1 else ''} free on Olificec – {titles}. {a['bio']}" if n else
            f"{a['name']}: featured on {nf} song{'s' if nf != 1 else ''} on Olificec – {titles}. {a['bio']}")[:300]
    photo = a.get("photo") or ""
    if photo:
        ph = f'<img src="{esc(photo)}" alt="{esc(a["name"])}" width="220" height="220" decoding="async" fetchpriority="high">'
    else:
        ph = f'<span class="ap-in" role="img" aria-label="{esc(a["name"])}">{esc(initials(a["name"]))}</span>'
    soc = dict(SOCIALS.get(a["slug"], {})); soc.pop("wikidata", None)
    for k, u in a["links"].items(): soc.setdefault(k, u)
    a["links"] = {k: u for k, u in soc.items() if str(u).startswith("https://")}
    links = "".join(f'<a href="{esc(u)}" target="_blank" rel="noopener me">{esc(k)}</a>' for k, u in a["links"].items())
    yt = news_yt(a["slug"])
    latest = ("".join(f'<a class="ly" href="{esc(x["u"])}" target="_blank" rel="noopener"><img src="https://i.ytimg.com/vi/{esc(x["id"])}/mqdefault.jpg" alt="" width="160" height="90" loading="lazy" decoding="async"><b>{esc(x["t"])}</b><small>YouTube · {esc(x["d"][:10])}</small></a>' for x in yt[:6]))
    chans = "".join(f'<a href="{esc(u)}" target="_blank" rel="noopener">YouTube: {esc(ch)}</a>' for u, (ch, o) in a["channels"].items() if u != a["links"].get("YouTube"))
    rel = [x for x in arts.values() if x["slug"] != a["slug"] and set(x["regions"]) & set(a["regions"])]
    rel = sorted(rel, key=lambda x: (-len(x["songs"]), x["name"]))[:10]
    img = (SITE + photo) if photo.startswith("/") else (photo or SITE + "/images/og-olificec.jpg")
    group = {"@type": "MusicGroup", "@id": url + "#artist", "name": a["name"], "url": url, "description": a["bio"], "genre": a["genres"], "image": img,
             "track": [{"@type": "MusicRecording", "name": s["title"], "url": f"{SITE}/song/{s['slug']}.html", **({"datePublished": str(s["year"])} if s.get("year") else {})} for s in (songs + feat)[:50]]}
    same = [u for k, u in a["links"].items() if u.startswith("https://")]
    if same: group["sameAs"] = same
    if a["videos"]:
        group["subjectOf"] = [{"@type": "VideoObject", "name": f"{v['artist']} – {v['title']}", "url": f"{SITE}/video/{v['slug']}.html", "thumbnailUrl": SITE + v["poster"],
                               "contentUrl": SITE + v["file"], "uploadDate": v.get("date", TODAY), "description": v.get("desc", "")} for v in a["videos"]]
    if a["slug"] == "temi-mills":
        group["@id"] = SITE + "/#temi"; group["recordLabel"] = {"@id": SITE + "/#org"}
        group["alternateName"] = TEMI_ALT
        group["foundingLocation"] = {"@type": "Place", "name": "Ikorodu, Lagos, Nigeria"}
        group["sameAs"] = list(dict.fromkeys((group.get("sameAs") or []) + TEMI_SAME))
    ld = [{"@context": "https://schema.org", "@graph": [
        {"@type": "ProfilePage", "@id": url, "url": url, "name": title, "mainEntity": {"@id": group["@id"]}, "isPartOf": {"@id": SITE + "/#site"}, "dateModified": a["updated"]},
        group,
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Artists", "item": SITE + "/artists.html"}, {"@type": "ListItem", "position": 3, "name": a["name"], "item": url}]}]}]
    has_dl = any(s.get("download") for s in songs + feat)
    main = f'''<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/artists.html">Artists</a> › <span>{esc(a["name"])}</span></nav>
<article class="ap" data-artist="{a["slug"]}">
<header class="ap-hero"><div class="ap-ph">{ph}</div>
<h1>{esc(a["name"])}</h1>
{'<p class="ap-aka">Temi Mills (TemiMills) · Olificec Music Entertainment, Ikorodu, Lagos</p>' if a["slug"] == "temi-mills" else ""}
{f'<p class="ap-says"><b>Olificec says:</b> {esc(sp_tagline(a["slug"]))} <a href="/street-pop.html" style="color:#f5c542">Street-Pop guide</a></p>' if sp_tagline(a["slug"]) else ""}
<p class="ap-sub">{f'{n} song{"s" if n != 1 else ""} on Olificec' if n else f'Featured on {nf} song{"s" if nf != 1 else ""}'}{f' · featured on {nf}' if n and nf else ""} · {esc(" / ".join(a["genres"]))}{(" · " + esc(", ".join(a["regions"]))) if a["regions"] else ""}</p>
<div class="ap-row"><button type="button" class="ap-fl" data-slug="{a["slug"]}" aria-pressed="false">Follow</button>
<button type="button" class="ap-sh" data-url="{url}" data-title="{esc(a["name"])} on Olificec" aria-label="Share {esc(a["name"])}"><svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5M5 13v7h14v-7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
<details class="ap-m ap-more"><summary aria-label="More">⋯</summary><div class="ap-md"><a href="/upload.html?claim={a["slug"]}">Claim this page</a><a href="/artists.html">All artists</a><a href="/dmca.html">Report a problem</a></div></details>
<button type="button" class="ap-play" aria-label="Play {esc(a["name"])}"><svg viewBox="0 0 24 24" width="30" height="30" aria-hidden="true"><path d="M8 5v14l11-7z" fill="currentColor"/></svg></button></div></header>
<section class="ap-pop" aria-labelledby="pop-h">{f'<h2 id="pop-h">Popular</h2><ol class="ap-list">{"".join(ap_row(i + 1, s) for i, s in enumerate(songs))}</ol>' if songs else ""}
{f'<h2 id="{"feat-h" if songs else "pop-h"}">Featured on</h2><ol class="ap-list ap-feat">{"".join(ap_row(i + 1, s) for i, s in enumerate(feat))}</ol>' if feat else ""}
{f'<h2 id="vid-h">Videos</h2><div class="vrow ap-vr">{"".join(vid_card(v) for v in a["videos"])}</div><p class="ap-note">Hosted by Olificec. Uploaded by the artist. <a href="/upload-video.html" style="color:#f5c542">Upload your video free</a></p>' if a["videos"] else ""}
<p class="ap-note">{"Free downloads: songs the artist uploaded to Olificec, or openly licensed tracks credited with their licence and source." if has_dl else "Played from the official YouTube player. Olificec does not host or copy these recordings: stream or download them on the official sites."}</p></section>
{f'<section class="ap-sec"><h2>Socials</h2><div class="ap-links">{links}</div><p class="ap-note">Official accounts from the artist&#39;s official sources (Wikidata, matched by their verified YouTube channel).</p></section>' if links else ""}
{f'<section class="ap-sec"><h2>Latest from {esc(a["name"])}</h2><div class="ap-ly">{latest}</div><p class="ap-note">Newest public uploads from the official YouTube channel. Each opens the original post.</p></section>' if latest else ""}
{news_box(a["slug"], "Latest news", "ap-sec ap-news")}
<section class="ap-sec"><h2>About</h2><p>{esc(a["bio"])}</p>{facts_html(a)}
{f'<div class="ap-links">{chans}</div>' if chans else ""}</section>
<section class="ap-sec ap-claim"><h2>Are you {esc(a["name"])} or their team?</h2><p>Claim this page to add your photo, bio and links, and put new songs in front of fans worldwide. It is free for every artist.</p>
<a class="ap-btn" href="/upload.html?claim={a["slug"]}">Claim this page &amp; upload free</a></section>
{(lambda ym: f'<section class="ap-sec"><h2>You might like</h2><ol class="ap-list ap-yml">{"".join(ap_row(i + 1, x) for i, x in enumerate(ym))}</ol></section>' if ym else "")(might_like({"slug": "", "genre": (songs or feat or [{}])[0].get("genre"), "region": (songs or feat or [{}])[0].get("region")}, [slugify(x) for s0 in songs[:10] for x in s0.get("feat", [])] + [slugify(x) for s0 in feat[:10] for x in artists_of(s0)], 6, excl=(a["slug"],)) if (songs or feat) else [])}
{f'<section class="ap-sec"><h2>Fans also like</h2><div class="ap-rel">{"".join(f"""<a href="/artist/{x['slug']}.html"><span class="ap-in s">{esc(initials(x['name']))}</span><b>{esc(x['name'])}</b></a>""" for x in rel)}</div></section>' if rel else ""}
</article>
<div class="mp" id="mp" hidden><div class="mp-v" id="mpv"></div><div class="mp-b"><span class="mp-c" id="mpc"></span><span class="mp-tx"><b id="mpt"></b><small id="mpa"></small></span><a id="mpl" href="#" class="mp-l">Song page</a><button type="button" id="mpx" aria-label="Close player">✕</button></div></div>'''
    return page(title, meta, path, "/artists.html", main, CSP, ld=ld, bodycls="dk",
                extra=f'<link rel="stylesheet" href="/artist.css?v={AV}">\n' + (VCSS if a["videos"] else "") + NCSS + "\n" + FCSS + (SPCSS if sp_tagline(a["slug"]) else ""),
                js=f'<script src="/js/artist.js?v={AV}" defer></script>\n<script src="/js/news-strip.js?v={AV}" defer></script>\n')

def write_artists(arts):
    os.makedirs(P("artist"), exist_ok=True)
    keep = set()
    for a in arts.values():
        name = a["slug"] + ".html"; keep.add(name)
        h = artist_page(a, arts); fp = P("artist", name)
        if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != h:
            open(fp, "w", encoding="utf-8").write(h)
    for f in os.listdir(P("artist")):
        if f.endswith(".html") and f not in keep: os.remove(P("artist", f)); log("removed artist", f)
    pub = [{"slug": a["slug"], "name": a["name"], "songs": len(a["songs"]), "updated": a["updated"], "regions": a["regions"],
            **({"feat": len(a["feat"])} if a.get("feat") else {}), **({"wd": 1} if a.get("wikidata") else {})}
           for a in sorted(arts.values(), key=lambda a: a["name"].lower()) if a["songs"] or a["videos"] or a.get("feat")]
    body = json.dumps({"artists": pub}, ensure_ascii=False, indent=0, sort_keys=True) + "\n"
    fp = P("data", "artists.json")
    if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != body: open(fp, "w", encoding="utf-8").write(body)

def world_charts(songs):
    """Olificec World Hot 10 for the music hub: world music first, one song per artist, Temi as one featured artist among many."""
    picks, seen_a, per_r = [], set(), {}
    for s in TRENDING:
        a = artists_of(s)[0]; r = s.get("region", "")
        if a in seen_a or per_r.get(r, 0) >= 2: continue
        picks.append(s); seen_a.add(a); per_r[r] = per_r.get(r, 0) + 1
        if len(picks) >= 10: break
    temi = next((x for x in TRENDING if x.get("featured")), None)
    if temi and temi not in picks:  # Temi as one featured artist among many, never dominating
        picks = [x for x in picks if artists_of(x)[0] != artists_of(temi)[0]][:9]; picks.insert(min(4, len(picks)), temi)
    ents = [{"position": i + 1, "title": s["title"], "artist": s["artist"], "cover": thumb_url(s), "link": f"/song/{s['slug']}.html", "show": True} for i, s in enumerate(picks)]
    obj = {"heading": "Olificec World Hot 10", "note": "Our picks from the Olificec catalogue across the world, by plays on Olificec. Not an official sales chart.", "entries": ents}
    body = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    fp = P("data", "charts.json")
    if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != body: open(fp, "w", encoding="utf-8").write(body)

def thumb_url(s):
    c = s.get("cover") or "/icons/olificec-192.png"
    if "i.ytimg.com" in c: c = c.replace("hqdefault", "mqdefault")
    return {"/images/adunni-cover.jpg": "/images/adunni-128.jpg", "/images/temi-mills-400.jpg": "/images/temi-mills-144.jpg"}.get(c, c)


def main():
    global CH, CSP, TRENDING, ARTISTS, VIDEOS, MOVIES
    CH = chrome(); CSP = csp_extend(CH[4])
    songs, fs_ok = load_all()
    assign_feats(songs)
    pvs = load_previews()
    for s in songs:
        if not s.get("audio") and s.get("kind") != "audio" and pvs.get(s["slug"], {}).get("kind"): s["pv"] = pvs[s["slug"]]
    for s in songs:
        if s.get("origin") == "olificec" and s.get("download"):
            cp = P(s["cover_local"].lstrip("/")) if s.get("cover_local") else None
            if tag_mp3(P(s["download"].lstrip("/")), s, cp): log("tagged", s["download"])
        host_artist_download(s)
        make_og(s)
    TRENDING = sorted(songs, key=lambda s: (-s.get("plays", 0), s.get("rank", 999), s["title"]))
    global PICKS  # stable picks for song pages: Temi's featured songs, promoted songs, then the hand-picked catalogue order
    PICKS = sorted(songs, key=lambda s: (not s.get("featured"), not s.get("promote"), s.get("rank", 999), s["title"]))[:12]
    for i, s in enumerate(TRENDING): s["trend"] = i + 1
    plays_history(songs)
    global SOCIALS
    try: SOCIALS = json.load(open(P("data", "socials.json"), encoding="utf-8")).get("artists", {})
    except Exception: SOCIALS = {}
    global STREETPOP
    STREETPOP = load_street_pop()
    VIDEOS = load_videos()
    ARTISTS = build_artists(songs)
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
    write_artists(ARTISTS)
    global MOVIES
    try: MOVIES = build_movies.build(sys.modules[__name__])  # /movies.html + /movie/<slug>.html from data/movies.json
    except Exception as e: log("movies", e); MOVIES = []
    try: build_tools.build(sys.modules[__name__])  # /lyrics-writer.html + /app.html
    except Exception as e: log("tools", e)
    write_search_index(songs)
    write_videos(VIDEOS)
    open(P("charts.html"), "w", encoding="utf-8").write(charts_page(songs))
    open(P("street-pop.html"), "w", encoding="utf-8").write(street_pop_page())
    world_charts(songs)
    for name, fn in (("upload.html", upload_page), ("advertise.html", advertise_page), ("dmca.html", dmca_page), ("play.html", play_page)):
        open(P(name), "w", encoding="utf-8").write(fn())
    live_ads()
    ix = open(P("index.html"), encoding="utf-8").read()
    ix2 = olf_bar.add_tab(with_movies_link(with_domains_link(re.sub(r"<!--PROMO-->.*?<!--/PROMO-->", lambda m: promo_block(songs), ix, flags=re.S))))
    if ix2 != ix: open(P("index.html"), "w", encoding="utf-8").write(ix2)
    try: olf_bar.stamp_static(ROOT)  # back bar on hand-made pages too (incl. new /p/ pages); home gets the loading line only
    except Exception as e: log("olf_bar", e)
    for s in songs:
        if s.get("origin") == "curated" and s["kind"] in OEMBED: s["oe"] = [open_url(s), s.get("cover", "")]
    pub = [{k: s.get(k) for k in ("slug", "artist", "title", "genre", "region", "year", "kind", "src", "cover", "og", "desc", "origin", "promote", "featured", "download", "plays", "trend", "added", "updated", "channel", "links", "fs_id", "oe", "audio")} for s in TRENDING]
    # compact public list (stays light on phones at 5,000 songs): drop empty fields, and the auto-written text of auto-pilot songs
    pub = [{k: v for k, v in x.items() if (v not in (None, "", {}, False) or k == "plays") and not (s.get("found") and k in ("desc", "links", "og", "oe"))}
           for x, s in zip(pub, TRENDING)]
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
    print(f"artists={len(ARTISTS)} songs={len(songs)} firestore={'ok' if fs_ok else 'unreachable'}")

if __name__ == "__main__":
    main()
