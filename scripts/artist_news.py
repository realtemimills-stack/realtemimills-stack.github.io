#!/usr/bin/env python3
"""Olificec artist news: headlines only (title, link, source, date) from free public RSS.

data/news/<artist-slug>.json   up to 8 recent headlines that name the artist (Google News RSS search)
data/news/world.json           world music news feed for the homepage (music news RSS + Google News)
No article text is copied; every item links to the original publisher. Each run refreshes the
artists checked longest ago (BATCH per run) so the free feeds are never hammered.
"""
import json, os, re, sys, time, unicodedata, urllib.request, urllib.parse, html
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
UA = {"User-Agent": "Mozilla/5.0 (compatible; OlificecBot/1.0; +https://olificec.dpdns.org)"}
BATCH = int(os.environ.get("OLF_NEWS_BATCH", "60"))  # every catalogue artist refreshed about every 6 h at 350 artists
BUDGET = int(os.environ.get("OLF_NEWS_BUDGET", "360"))  # seconds of per-artist fetching (job limit is 10 min)
KEEP, MAX_AGE = 8, 45  # headlines per artist, days
BLOG_FEEDS = [  # music blogs' public RSS: headline, date, source and link only
    ("NotJustOk", "https://notjustok.com/feed/"),
    ("Pulse Nigeria", "https://www.pulse.ng/entertainment/music/rss"),
    ("TooXclusive", "https://tooxclusive.com/feed/"),
    ("Billboard", "https://www.billboard.com/c/music/music-news/feed/"),
    ("Rolling Stone", "https://www.rollingstone.com/music/music-news/feed/"),
    ("Complex", "https://www.complex.com/music/rss"),
    ("OkayAfrica", "https://www.okayafrica.com/feeds/feed.rss"),
]
WORLD_FEEDS = BLOG_FEEDS + [
    ("Billboard", "https://www.billboard.com/feed/"),
    ("Rolling Stone", "https://www.rollingstone.com/music/music-news/feed/"),
    ("NME", "https://www.nme.com/news/music/feed"),
    ("Google News", "https://news.google.com/rss/search?q=" + urllib.parse.quote('Afrobeats OR amapiano OR "K-pop" OR reggaeton OR Bollywood music when:2d') + "&hl=en&gl=US&ceid=US:en"),
    ("Google News", "https://news.google.com/rss/search?q=" + urllib.parse.quote("Nigerian music OR Naija music when:2d") + "&hl=en-NG&gl=NG&ceid=NG:en"),
    ("Bing News", "https://www.bing.com/news/search?format=rss&q=" + urllib.parse.quote("Afrobeats OR amapiano OR K-pop music")),
    ("Bing News", "https://www.bing.com/news/search?format=rss&q=" + urllib.parse.quote("new music release")),
]
log = lambda *a: print(*a, file=sys.stderr)
NOW = datetime.now(timezone.utc)

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

def fetch(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r: return r.read()

def when(x):
    for f in (lambda v: parsedate_to_datetime(v), lambda v: datetime.fromisoformat(v.replace("Z", "+00:00"))):
        try:
            d = f(x)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except Exception: pass
    return None

def items(xml, default_src):
    out = []
    try: root = ET.fromstring(xml)
    except Exception as e: log("xml", default_src, e); return out
    for it in root.iter("item"):
        t = html.unescape((it.findtext("title") or "").strip()); u = (it.findtext("link") or "").strip()
        d = when(it.findtext("pubDate") or "")
        src_el = it.find("source")
        if src_el is None: src_el = it.find("{https://www.bing.com/news/search?q=%22x%22&format=rss}Source")
        if src_el is None:
            for ch in it:
                if ch.tag.endswith("}Source"): src_el = ch
        src = (src_el.text if src_el is not None and src_el.text else default_src).strip()
        if "bing.com/news/apiclick" in u:  # Bing wraps the publisher link; keep the original
            q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query).get("url", [""])[0]
            if q.startswith("http"): u = q.replace("http://", "https://", 1) if q.startswith("http://") else q
        if default_src == "Google News" or "news.google.com" in u:
            t = re.sub(r"\s+-\s+" + re.escape(src) + r"$", "", t)  # Google adds " - Publisher" to titles
        if t and u.startswith("https://") and d:
            out.append({"t": t[:200], "u": u[:600], "s": src[:60], "d": d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")})
    return out

def fresh(lst, keep):
    cut = (NOW - timedelta(days=MAX_AGE)).strftime("%Y-%m-%dT%H:%MZ")
    seen, out = set(), []
    for x in sorted(lst, key=lambda x: x["d"], reverse=True):
        k = norm(x["t"])[:80]
        if x["d"] < cut or k in seen: continue
        seen.add(k); out.append(x)
    return out[:keep]

def write(path, obj):
    body = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    if not os.path.exists(path) or open(path, encoding="utf-8").read() != body:
        open(path, "w", encoding="utf-8").write(body); return True
    return False

AMBIG = {"ive", "dave", "raye", "spice", "fido", "tems", "rema", "psy", "sza", "bts", "dadju", "gims", "tayc", "koffee", "adele", "usher", "drake", "tyla", "zuchu", "shaggy", "dj snake", "mehta", "alma", "yuhup"}
def mentions(title, name):
    """Headline names the artist: whole-word match; short or common-word names must match with their exact capitals."""
    n = norm(name)
    if len(n) < 3: return False
    if n in AMBIG or len(n) <= 4:
        return re.search(r"(?<![\w])" + re.escape(name) + r"(?![\w])", title) is not None
    return f" {n} " in f" {norm(title)} "

def own_channels():
    """artist slug -> channel id of the artist's OWN YouTube channel (from the verified catalogue + data/channels.json)."""
    try: ids = json.load(open(P("data", "channels.json"), encoding="utf-8"))
    except Exception: ids = {}
    cat = json.load(open(P("data", "catalog.json"), encoding="utf-8"))["songs"]
    out = {}
    for s in cat:
        ch, cu = s.get("channel", ""), s.get("channel_url", "")
        a = re.split(r"\s*(?:&|,)\s*", s["artist"])[0] if s["artist"] != "Bob Marley & The Wailers" else s["artist"]
        n, c = norm(a).replace(" ", ""), norm(ch).replace(" ", "")
        if ids.get(cu) and n and (n in c or (c.endswith("vevo") and c[:-4] and c[:-4] in n)):
            out.setdefault(slug(a), ids[cu])
    return out

def slug(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9]+", "-", s).strip("-"))[:90].strip("-")

def youtube_latest(cid):
    """Newest public uploads from the artist's own channel RSS: title, link, date, video id (thumbnail is hotlinked from YouTube, never copied)."""
    root = ET.fromstring(fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"))
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    out = []
    for e in root.findall("a:entry", ns)[:6]:
        vid = e.findtext("yt:videoId", "", ns); d = when(e.findtext("a:published", "", ns) or "")
        link = e.find("a:link", ns); u = link.get("href") if link is not None else f"https://www.youtube.com/watch?v={vid}"
        if vid and d: out.append({"t": (e.findtext("a:title", "", ns) or "")[:200], "u": u, "id": vid, "d": d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")})
    return out

WD_PROPS = {"Instagram": ("P2003", "https://www.instagram.com/{}/"), "TikTok": ("P7085", "https://www.tiktok.com/@{}"), "X": ("P2002", "https://x.com/{}"),
            "Facebook": ("P2013", "https://www.facebook.com/{}"), "Spotify": ("P1902", "https://open.spotify.com/artist/{}"),
            "YouTube": ("P2397", "https://www.youtube.com/channel/{}"), "Official site": ("P856", "{}")}
def socials(arts, chans):
    """Official accounts from Wikidata, matched through the artist's verified YouTube channel id and checked against the artist's name. Weekly."""
    fp = P("data", "socials.json")
    try: old = json.load(open(fp, encoding="utf-8"))
    except Exception: old = {}
    if old.get("checked", "") > (NOW - timedelta(days=7)).strftime("%Y-%m-%d") and not os.environ.get("OLF_SOCIALS"): return False
    rev = {cid: sl for sl, cid in chans.items()}
    names = {a["slug"]: a["name"] for a in arts}
    sel = " ".join(f"?{k.replace(' ', '')}" for k in WD_PROPS)
    opt = " ".join(f"OPTIONAL {{ ?item wdt:{p} ?{k.replace(' ', '')} }}" for k, (p, _) in WD_PROPS.items() if p != "P2397")
    q = (f"SELECT ?yt ?itemLabel {sel.replace('?YouTube', '')} WHERE {{ VALUES ?yt {{ {' '.join(chr(34) + c + chr(34) for c in rev)} }} ?item wdt:P2397 ?yt . {opt} "
         "SERVICE wikibase:label { bd:serviceParam wikibase:language \"en\". } }")
    req = urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": q, "format": "json"}).encode(),
                                 headers={"User-Agent": "OlificecBot/1.0 (https://olificec.dpdns.org; ogmakeway@gmail.com)", "Accept": "application/sparql-results+json"})
    rows = json.loads(urllib.request.urlopen(req, timeout=90).read())["results"]["bindings"]
    out = {}
    for b in rows:
        sl = rev.get(b["yt"]["value"]); lab = b.get("itemLabel", {}).get("value", "")
        if not sl or norm(names.get(sl, "")) not in norm(lab) and norm(lab) not in norm(names.get(sl, "")): continue
        x = out.setdefault(sl, {"wikidata": "", "YouTube": WD_PROPS["YouTube"][1].format(b["yt"]["value"])})
        for k, (p, fmt) in WD_PROPS.items():
            v = b.get(k.replace(" ", ""), {}).get("value")
            if v and k not in x and (k != "Official site" or v.startswith("https://")): x[k] = fmt.format(v)
    body = {"checked": NOW.strftime("%Y-%m-%d"), "source": "Wikidata (CC0), matched by each artist's verified YouTube channel", "artists": out}
    return write(fp, body)

def main():
    os.makedirs(P("data", "news"), exist_ok=True)
    arts = json.load(open(P("data", "artists.json"), encoding="utf-8")).get("artists", [])
    # at ~1,400 artists: headlines only for main catalogue artists and featured artists with a Wikidata profile
    # (short unknown feature names like "St" or "Ego" would only pull in unrelated headlines)
    arts = [a for a in arts if a.get("songs") or a.get("wd")]
    state = {}
    for a in arts:
        fp = P("data", "news", a["slug"] + ".json")
        try: state[a["slug"]] = json.load(open(fp, encoding="utf-8"))
        except Exception: state[a["slug"]] = {"artist": a["name"], "checked": "", "items": []}
    order = sorted(arts, key=lambda a: state[a["slug"]].get("checked", ""))[:BATCH]
    changed = 0
    chans = own_channels()
    try: changed += bool(socials(arts, chans))
    except Exception as e: log("socials", e)
    blog = []
    for src, u in BLOG_FEEDS:
        try: blog += items(fetch(u), src)
        except Exception as e: log("blog feed", src, e)
    t0 = time.time()
    for a in order:
        if time.time() - t0 > BUDGET: log("time budget used, rest next run"); break
        name = a["name"]; key = norm(name)
        q = f'"{name}"' + (" music" if len(name) <= 4 or name.isupper() else "")
        u = "https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:30d") + "&hl=en&gl=US&ceid=US:en"
        try: got = items(fetch(u), "Google News")
        except Exception as e:
            log("google news", name, e)
            try: got = items(fetch("https://www.bing.com/news/search?format=rss&q=" + urllib.parse.quote(q)), "Bing News")
            except Exception as e2: log("bing news", name, e2); got = None
        st = state[a["slug"]]
        if got is not None:
            got = [x for x in got if mentions(x["t"], name)]  # headline must name the artist
            got += [x for x in blog if mentions(x["t"], name)]
            st["items"] = fresh(got + st.get("items", []), KEEP)
            st["checked"] = NOW.strftime("%Y-%m-%dT%H:%MZ")
        st["artist"] = name
        if a["slug"] in chans:
            try: st["yt"] = youtube_latest(chans[a["slug"]])
            except Exception as e: log("yt rss", name, e)
        changed += write(P("data", "news", a["slug"] + ".json"), st)
        time.sleep(1.2)
    in_order = {a["slug"] for a in order}
    for a in arts:  # blog headlines reach every matching artist each run, not only this batch
        if a["slug"] in in_order: continue
        hit = [x for x in blog if mentions(x["t"], a["name"])]
        if hit:
            st = state[a["slug"]]; st["items"] = fresh(hit + st.get("items", []), KEEP); st["artist"] = a["name"]
            changed += write(P("data", "news", a["slug"] + ".json"), st)
    world = []
    for src, u in WORLD_FEEDS:
        try: world += items(fetch(u), src)
        except Exception as e: log("feed", src, e)
    try: old = json.load(open(P("data", "news", "world.json"), encoding="utf-8")).get("items", [])
    except Exception: old = []
    # tag world items with the catalogue artist they mention, so the homepage can link to the artist page
    allit = fresh(world + old, 40)
    for x in allit:
        t = " " + norm(x["t"]) + " "
        x.pop("a", None)
        for a in sorted(arts, key=lambda a: -len(a["name"])):
            if mentions(x["t"], a["name"]): x["a"] = a["slug"]; break
    changed += write(P("data", "news", "world.json"), {"items": allit})
    print(f"artists_checked={len(order)} files_changed={changed} world={len(allit)}")

if __name__ == "__main__":
    main()
