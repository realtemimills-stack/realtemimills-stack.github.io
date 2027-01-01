#!/usr/bin/env python3
"""Refreshes data/*.json and sitemap.xml from public feeds. Writes files only when content changed."""
import json, os, re, sys, html, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SITE = "https://olificec.dpdns.org"
YT = "https://www.youtube.com/feeds/videos.xml?channel_id=UCpMwQR4cqXyrIAELvBnPLRw"
BLOG = "https://www.blogger.com/feeds/8442382260057193117/posts/default?alt=json&max-results=150"
FEEDS = [["NotjustOk", "https://notjustok.com/category/news/feed/"], ["BellaNaija", "https://www.bellanaija.com/category/scoop/feed/"],
         ["Tooxclusive", "https://tooxclusive.com/feed/"], ["JustNaija", "https://justnaija.com/feed/"],
         ["NaijaVibes", "https://www.naijavibes.com/feed"], ["TheNET.ng", "https://www.thenet.ng/feed/"]]
US_FEEDS = [["Billboard", "https://www.billboard.com/feed/"], ["Variety", "https://variety.com/v/music/feed/"],
            ["Rolling Stone", "https://www.rollingstone.com/music/music-news/feed/"]]
MAX_ITEMS = 30
STATIC = [("/", "1.0"), ("/music-hub.html", "0.9"), ("/news.html", "0.9"), ("/links.html", "0.9"), ("/search.html", "0.8"), ("/advertise.html", "0.8"),
          ("/community.html", "0.7"), ("/map.html", "0.6"), ("/embed.html", "0.5"), ("/artists.html", "0.9"), ("/upload.html", "0.7"), ("/dmca.html", "0.5"),
          ("/videos.html", "0.8"), ("/upload-video.html", "0.6"), ("/charts.html", "0.8"), ("/street-pop.html", "0.8"), ("/movies.html", "0.9"), ("/lyrics-writer.html", "0.7"), ("/app.html", "0.7")]
UA = {"User-Agent": "Mozilla/5.0 (compatible; OlificecBot/1.0; +https://olificec.dpdns.org)"}
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/", "content": "http://purl.org/rss/1.0/modules/content/"}
report = {}

def get(url, timeout=25):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()

def text(h):
    h = re.sub(r"<[^>]+>", " ", h or "")
    return re.sub(r"\s+", " ", html.unescape(h)).strip()

def short(s, n=140):
    return s if len(s) <= n else re.sub(r"\s\S*$", "", s[:n - 3]) + "…"

def write_json(name, obj):
    """Write data/<name> only if the payload (ignoring generated_at) changed. Returns True if written."""
    path = os.path.join(DATA, name)
    old = None
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
    except Exception:
        pass
    if old is not None and {k: v for k, v in old.items() if k != "generated_at"} == {k: v for k, v in obj.items() if k != "generated_at"}:
        return False
    obj = dict(obj, generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    os.makedirs(DATA, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return True

def youtube():
    root = ET.fromstring(get(YT))
    vids = []
    for e in root.findall("a:entry", NS)[:12]:
        vid = e.findtext("yt:videoId", "", NS)
        link = e.find("a:link", NS)
        thumb = e.find("media:group/media:thumbnail", NS)
        desc = e.findtext("media:group/media:description", "", NS)
        vids.append({"id": vid, "title": e.findtext("a:title", "", NS),
                     "url": link.get("href") if link is not None else f"https://www.youtube.com/watch?v={vid}",
                     "thumbnail": thumb.get("url") if thumb is not None else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                     "published": e.findtext("a:published", "", NS), "description": short(text(desc), 200)})
    return {"channel": "https://www.youtube.com/@temimillsmusic", "videos": vids}

def blog():
    d = json.loads(get(BLOG))
    posts = []
    for e in d.get("feed", {}).get("entry", []):
        url = next((l["href"] for l in e.get("link", []) if l.get("rel") == "alternate"), "")
        img = (e.get("media$thumbnail") or {}).get("url", "")
        if img:
            img = re.sub(r"/s72(-c)?/", "/w600/", img).replace("/default.jpg", "/hqdefault.jpg")
        else:
            m = re.search(r'<img[^>]+src="([^"]+)"', (e.get("content") or e.get("summary") or {}).get("$t", ""))
            img = m.group(1) if m else ""
        posts.append({"title": e["title"]["$t"], "url": url.replace("http://", "https://"), "image": img,
                      "published": e["published"]["$t"], "updated": e["updated"]["$t"],
                      "labels": [c["term"] for c in e.get("category", [])],
                      "excerpt": short(text((e.get("content") or e.get("summary") or {}).get("$t", "")), 180)})
    return {"blog": "https://olificecmusic.blogspot.com/", "posts": posts}

def rss_items(src, url):
    root = ET.fromstring(get(url))
    out = []
    for it in root.iter("item"):
        title = text(it.findtext("title", ""))
        link = (it.findtext("link", "") or "").strip()
        desc = it.findtext("description", "") or ""
        body = it.findtext("content:encoded", "", NS) or ""
        img = ""
        for tag in ("media:content", "media:thumbnail"):
            el = it.find(tag, NS)
            if el is not None and el.get("url"):
                img = el.get("url"); break
        if not img:
            enc = it.find("enclosure")
            if enc is not None and "image" in (enc.get("type") or "image"):
                img = enc.get("url") or ""
        if not img:
            m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', body + desc, re.I)
            img = m.group(1) if m else ""
        x = re.sub(r"The post .*appeared first on.*$", "", text(desc), flags=re.I).strip()
        pub = it.findtext("pubDate", "")
        try:
            ts = int(datetime.strptime(pub.strip()[:25], "%a, %d %b %Y %H:%M:%S").replace(tzinfo=timezone.utc).timestamp())
        except Exception:
            ts = 0
        if title and re.match(r"https?://", link):
            out.append({"s": src, "t": title, "u": link, "i": img, "x": short(x), "ts": ts,
                        "d": datetime.fromtimestamp(ts, timezone.utc).strftime("%a %b %d %Y") if ts else ""})
        if len(out) >= 12:
            break
    out.sort(key=lambda p: -p["ts"])
    return out

def collect(feeds):
    lists = []
    for src, url in feeds:
        try:
            lists.append(rss_items(src, url)); report[src] = "ok"
        except Exception as ex:
            lists.append([]); report[src] = f"failed: {type(ex).__name__}"
    items, seen = [], set()
    for i in range(12):  # round-robin so every source gets a slot, newest first within each
        for a in lists:
            if i < len(a):
                key = re.sub(r"\W+", "", a[i]["t"].lower())[:60]
                if a[i]["u"] not in seen and key not in seen:
                    seen.add(a[i]["u"]); seen.add(key); items.append(a[i])
    return {"items": items[:MAX_ITEMS]}

def naija():
    return collect(FEEDS)

def us():
    return collect(US_FEEDS)

def sitemap(posts):
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = os.path.join(ROOT, "sitemap.xml")
    try:
        old = open(path, encoding="utf-8").read()
    except Exception:
        old = ""
    def body(day):
        rows = [f"<url><loc>{SITE}{p}</loc><lastmod>{day}</lastmod><priority>{pr}</priority></url>" for p, pr in STATIC]
        try:  # one page per song in the catalogue (built by scripts/build_catalog.py)
            for sg in json.load(open(os.path.join(DATA, "songs.json"), encoding="utf-8")).get("songs", []):
                rows.append(f"<url><loc>{SITE}/song/{sg['slug']}.html</loc><lastmod>{sg.get('updated', day)[:10]}</lastmod><priority>0.7</priority></url>")
        except Exception:
            pass
        try:  # Olificec-hosted videos (artist uploads only)
            for v in json.load(open(os.path.join(DATA, "olf-videos.json"), encoding="utf-8")).get("videos", []):
                if v.get("slug"): rows.append(f"<url><loc>{SITE}/video/{v['slug']}.html</loc><lastmod>{v.get('date', day)[:10]}</lastmod><priority>0.6</priority></url>")
        except Exception:
            pass
        try:  # free movies (built by scripts/build_movies.py)
            for mv in json.load(open(os.path.join(DATA, "movies.json"), encoding="utf-8")).get("films", []):
                if mv.get("slug"): rows.append(f"<url><loc>{SITE}/movie/{mv['slug']}.html</loc><lastmod>{mv.get('added', day)[:10]}</lastmod><priority>0.6</priority></url>")
        except Exception:
            pass
        try:  # one profile page per artist (built by scripts/build_catalog.py)
            for ar in json.load(open(os.path.join(DATA, "artists.json"), encoding="utf-8")).get("artists", []):
                rows.append(f"<url><loc>{SITE}/artist/{ar['slug']}.html</loc><lastmod>{ar.get('updated', day)[:10]}</lastmod><priority>0.6</priority></url>")
        except Exception:
            pass
        for p in posts:
            if p.get("url") and p["url"].startswith(SITE + "/"):  # sitemap may only list this host; the blog has its own sitemap
                rows.append(f"<url><loc>{html.escape(p['url'])}</loc><lastmod>{p['updated'][:10]}</lastmod><priority>0.6</priority></url>")
        return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n"
    # Only bump the homepage date when the list of URLs/post dates actually changed.
    strip = lambda s: re.sub(r"<lastmod>[^<]*</lastmod><priority>(1\.0|0\.[5-9])</priority></url>", "", s)
    m = re.search(r"<lastmod>([^<]+)</lastmod>", old)
    keep = m.group(1) if m else today
    if old and strip(body(keep)) == strip(old) and "dpdns.org/news.html" in old:
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(body(today))
    return True

def main():
    changed, errors = [], []
    jobs = [("youtube.json", youtube), ("blog.json", blog), ("naija-news.json", naija), ("us-news.json", us)]
    posts = None
    for name, fn in jobs:
        try:
            obj = fn()
            if name == "blog.json":
                posts = obj["posts"]
            if name.endswith("news.json") and not obj["items"]:
                raise RuntimeError("no items from any feed")
            if write_json(name, obj):
                changed.append(name)
            report[name] = "ok"
        except Exception as ex:
            errors.append(f"{name}: {type(ex).__name__}: {ex}"); report[name] = "failed"
    if posts is not None:
        try:
            if sitemap(posts):
                changed.append("sitemap.xml")
        except Exception as ex:
            errors.append(f"sitemap.xml: {ex}")
    status = {"last_check": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "changed": changed, "errors": errors, "sources": report}
    prev = {}
    try:
        prev = json.load(open(os.path.join(DATA, "status.json"), encoding="utf-8"))
    except Exception:
        pass
    status["last_update"] = status["last_check"] if changed else prev.get("last_update", "")
    # Nothing new: leave status.json alone (no commit) unless the last heartbeat is over 7 days old.
    # Weekly heartbeat keeps the schedule active.
    try:
        age = (datetime.now(timezone.utc) - datetime.strptime(prev.get("last_check", ""), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)).days
    except Exception:
        age = 999
    if not changed and not errors and age < 7:
        print("No changes."); print(json.dumps(status, indent=1)); return
    with open(os.path.join(DATA, "status.json"), "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=1); f.write("\n")
    print(json.dumps(status, indent=1))
    if len(errors) == len(jobs):
        sys.exit(1)

if __name__ == "__main__":
    main()
