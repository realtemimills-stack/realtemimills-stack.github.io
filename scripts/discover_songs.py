#!/usr/bin/env python3
"""Olificec catalogue auto-pilot: finds new official releases by itself, daily.

Source: the public YouTube RSS feed of each artist's OWN official channel already in data/catalog.json
(artist channel or the artist's VEVO). Every new upload is checked with YouTube oEmbed (real, embeddable,
uploaded by that same official channel) and must be titled as an official video/audio. Accepted songs are
added to data/catalog.json; scripts/build_catalog.py then makes the song page (official embed inside the
Olificec frame) and updates the artist page, charts, sitemap.
Never downloads or re-hosts any audio or video. Free: GitHub Actions + public feeds only.
"""
import json, os, re, sys, unicodedata, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9", "Cookie": "CONSENT=YES+1"}
MAX_NEW = int(os.environ.get("OLF_MAX_NEW", "8"))      # new songs per run, keeps the catalogue curated
MAX_AGE_DAYS = int(os.environ.get("OLF_MAX_AGE", "21"))
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}
OFFICIAL = re.compile(r"official\s*(music\s*)?(video|audio|visuali[sz]er|mv)|\bM/?V\b|clip officiel|video oficial|visuali[sz]er", re.I)
SKIP = re.compile(r"teaser|trailer|behind the scenes|\bbts\b(?! \()|interview|reaction|snippet|preview|#shorts|\bshorts?\b|lyric|karaoke|instrumental|sped up|slowed|"
                  r"\blive\b|performance|tour|documentary|episode|podcast|unboxing|vlog|countdown|making of|dance practice|challenge", re.I)
log = lambda *a: print(*a, file=sys.stderr)

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)

def get(u, t=25):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read().decode("utf-8", "ignore")

def own_channel(artist, ch):
    n, c = norm(artist), norm(ch)
    return bool(n) and (n in c or (c.endswith("vevo") and c[:-4] and c[:-4] in n))

def channel_id(url, cache):
    if cache.get(url): return cache[url]
    cid = ""
    try:
        h = get(url)
        m = (re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"', h) or re.search(r'"externalId":"(UC[\w-]{22})"', h)
             or re.search(r'<meta itemprop="identifier" content="(UC[\w-]{22})"', h))
        cid = m.group(1) if m else ""
    except Exception as e:
        log("channel page", url, e)
    cache[url] = cid
    return cid

def oembed(vid):
    try: return json.loads(get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json", 15))
    except Exception: return None

def clean_title(t, artist):
    """'Artist - Song (Official Video) ft. X' -> 'Song (feat. X)'."""
    x = t
    parts = re.split(r"\s+[-–—|]\s+", x, maxsplit=1)
    if len(parts) == 2 and norm(artist)[:5] in norm(parts[0]): x = parts[1]
    elif len(parts) == 2 and norm(artist)[:5] in norm(parts[1]): x = parts[0]
    feat = re.search(r"\b(?:ft\.?|feat\.?|featuring)\s+([^()\[\]|]+)", x, re.I)
    x = re.sub(r"[\(\[][^)\]]*(official|video|audio|visuali|mv|clip|oficial|lyric|dir\.|prod\.)[^)\]]*[\)\]]", "", x, flags=re.I)
    x = re.sub(r"\b(?:ft\.?|feat\.?|featuring)\s+[^()\[\]|]+", "", x, flags=re.I)
    x = re.sub(r"\b(official\s*(music\s*)?(video|audio|visuali[sz]er)|M/?V)\b", "", x, flags=re.I)
    x = re.sub(r"[\"'‘’“”]", "", x).strip(" -–|:")
    x = re.sub(r"\s{2,}", " ", x).strip()
    if feat and x: x += f" (feat. {feat.group(1).strip(' -,')})"
    return x[:120]

def main():
    cat_p = P("data", "catalog.json")
    cat = json.load(open(cat_p, encoding="utf-8"))
    songs = cat["songs"]
    have_src = {s.get("src") for s in songs}
    have_key = {(norm(s["artist"]), norm(re.split(r"\s*[\(\[]", s["title"])[0])) for s in songs}
    try: cache = json.load(open(P("data", "channels.json"), encoding="utf-8"))
    except Exception: cache = {}
    # artist -> (official channel url, channel name, genre, region) from songs already verified in the catalogue
    chans = {}
    for s in songs:
        cu, ch = s.get("channel_url", ""), s.get("channel", "")
        if s.get("origin") != "curated" or not cu.startswith("https://www.youtube.com/") or not ch or ch.endswith(" - Topic"): continue
        main_artist = re.split(r"\s*(?:&|,)\s*", s["artist"])[0]
        if not own_channel(main_artist, ch): continue
        chans.setdefault(cu, {"artist": main_artist, "channel": ch, "genre": s["genre"], "region": s.get("region", "")})
    now = datetime.now(timezone.utc); cutoff = now - timedelta(days=MAX_AGE_DAYS)
    found = []
    import concurrent.futures as cf
    def fetch(cu):
        cid = channel_id(cu, cache)
        if not cid: return cu, None
        try: return cu, ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"))
        except Exception as e: log("feed", cu, e); return cu, None
    with cf.ThreadPoolExecutor(8) as ex: feeds = list(ex.map(fetch, list(chans)))
    for cu, root in feeds:
        meta = chans[cu]
        if root is None: continue
        for e in root.findall("a:entry", NS):
            vid = e.findtext("yt:videoId", "", NS); title = e.findtext("a:title", "", NS)
            pub = e.findtext("a:published", "", NS)
            try: when = datetime.fromisoformat(pub.replace("Z", "+00:00"))
            except Exception: continue
            if when < cutoff or vid in have_src: continue
            if not OFFICIAL.search(title) or SKIP.search(title): continue
            link = e.find("a:link", NS)
            if link is not None and "/shorts/" in (link.get("href") or ""): continue
            found.append((when, vid, title, cu, meta))
    found.sort(reverse=True)
    added = []
    for when, vid, title, cu, meta in found:
        if len(added) >= MAX_NEW: break
        oe = oembed(vid)  # real + embeddable + same official channel
        if not oe or norm(oe.get("author_name", "")) != norm(meta["channel"]): log("oembed rejected", vid, title); continue
        t = clean_title(oe.get("title") or title, meta["artist"])
        if len(t) < 1: continue
        key = (norm(meta["artist"]), norm(re.split(r"\s*[\(\[]", t)[0]))
        if key in have_key: continue
        rank = max([s.get("rank", 0) for s in songs] + [100]) + 1
        s = {"artist": meta["artist"], "title": t, "genre": meta["genre"], "region": meta["region"], "year": when.year, "kind": "youtube", "src": vid,
             "channel": oe["author_name"], "channel_url": oe.get("author_url", cu), "cover": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", "desc": "",
             "links": {"YouTube": f"https://www.youtube.com/watch?v={vid}"}, "origin": "curated", "promote": False, "featured": False, "download": "",
             "rank": rank, "auto": True, "found": now.strftime("%Y-%m-%d")}
        songs.append(s); have_src.add(vid); have_key.add(key); added.append(s)
        log("added", meta["artist"], "-", t, vid)
    if added:
        json.dump(cat, open(cat_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(cache, open(P("data", "channels.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    print(f"channels={len(chans)} candidates={len(found)} added={len(added)}")

if __name__ == "__main__":
    main()
