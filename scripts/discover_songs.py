#!/usr/bin/env python3
"""Olificec catalogue auto-pilot: finds new official releases by itself, daily.

Source: the public YouTube RSS feed of each artist's OWN official channel already in data/catalog.json
(artist channel or the artist's VEVO). Every new upload is checked with YouTube oEmbed (real, embeddable,
uploaded by that same official channel) and must be titled as an official video/audio. Accepted songs are
added to data/catalog.json; scripts/build_catalog.py then makes the song page (official embed inside the
Olificec frame) and updates the artist page, charts, sitemap.
Never downloads or re-hosts any audio or video. Free: GitHub Actions + public feeds only.
"""
import json, os, re, sys, unicodedata, urllib.request, urllib.parse  # noqa
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9", "Cookie": "CONSENT=YES+1"}
MAX_NEW = int(os.environ.get("OLF_MAX_NEW", "20"))     # new releases per run from channels already in the catalogue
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
    x = re.sub(r"\s*[-–|]\s*clip officiel\s*$", "", t, flags=re.I)
    if not re.search(r"\s[-–—|]\s", x): x = re.sub(r"^(.{2,60}?)\s*[-–—]\s+", r"\1 - ", x, count=1)  # "Artist- Song"
    parts = re.split(r"\s+[-–—|]\s+", x, maxsplit=1)
    if len(parts) == 2 and norm(artist)[:5] in norm(parts[0]): x = parts[1]
    elif len(parts) == 2 and norm(artist)[:5] in norm(parts[1]): x = parts[0]
    feat = re.search(r"\b(?:ft\.?|feat\.?|featuring)\s+([^()\[\]|]+)", x, re.I)
    x = re.sub(r"[\(\[][^)\]]*(official|video|audio|visuali|mv|clip|oficial|lyric|dir\.|prod\.)[^)\]]*[\)\]]", "", x, flags=re.I)
    x = re.sub(r"\b(?:ft\.?|feat\.?|featuring)\s+[^()\[\]|]+", "", x, flags=re.I)
    x = re.sub(r"\b(official\s*(music\s*)?(video|audio|visuali[sz]er)|M/?V)\b", "", x, flags=re.I)
    x = re.sub(r"[\"“”]", "", x); x = re.sub(r"\(\s*\)|\[\s*\]", "", x)
    x = re.sub(r"^['‘’]+|['‘’]+$", "", x.strip()).strip(" -–|:")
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


# =====================================================================================================
# v2 (2026-12-31): growth toward 5,000 songs.
#   seeds    weekly: data/seed-artists.json from Wikidata (CC0: African musicians with an official
#            YouTube channel id, P2397) + emerging acts (Audiomack chart artists and catalogue
#            collaborators, kept only when YouTube marks their channel as an official artist channel).
#            Also fills data/artist-info.json profiles (facts from Wikidata, own-written bio, freely
#            licensed Wikimedia Commons photo with credit) without touching hand-written entries.
#   backfill daily: popular + latest official uploads (YouTube RSS playlists UULP/UULF) from seed
#            artists with fewer than PER_ARTIST songs, each checked with YouTube oEmbed.
#   audio    daily: official audio embed per song: the artist's verified Audiomack page first, then
#            the artist's official SoundCloud (from Wikidata). Checked with each site's oEmbed.
# Never downloads or re-hosts audio or video.
# =====================================================================================================
import time, concurrent.futures as cf
WD_UA = {"User-Agent": "OlificecBot/1.0 (https://olificec.dpdns.org; ogmakeway@gmail.com)", "Accept": "application/sparql-results+json"}
PER_ARTIST = int(os.environ.get("OLF_PER_ARTIST", "12"))
AUDIO_MAX = int(os.environ.get("OLF_AUDIO_MAX", "200"))        # audio embeds checked per run
AM_FIND_MAX = int(os.environ.get("OLF_AM_FIND", "30"))         # artists probed for an Audiomack page per run
BUDGET = float(os.environ.get("OLF_BUDGET", "600"))            # seconds; stop early and save
T0 = time.time()
over = lambda: time.time() - T0 > BUDGET
COUNTRIES = {"Q1033": "Naija", "Q117": "Ghana", "Q258": "South Africa", "Q114": "East Africa", "Q924": "East Africa", "Q1036": "East Africa", "Q1037": "East Africa",
             "Q115": "East Africa", "Q974": "Francophone Africa", "Q1008": "Francophone Africa", "Q1009": "Francophone Africa", "Q1041": "Francophone Africa",
             "Q912": "Francophone Africa", "Q962": "Francophone Africa", "Q945": "Francophone Africa", "Q971": "Francophone Africa", "Q1000": "Francophone Africa",
             "Q965": "Francophone Africa", "Q1006": "Francophone Africa", "Q954": "Africa", "Q953": "Africa", "Q1020": "Africa", "Q916": "Africa", "Q1029": "Africa",
             "Q1044": "Africa", "Q1014": "Africa", "Q963": "Africa", "Q1030": "Africa"}
OCC = "wd:Q177220 wd:Q2252262 wd:Q639669 wd:Q488205 wd:Q130857 wd:Q183945 wd:Q753110 wd:Q36834"
AFRO = re.compile(r"afro|amapiano|highlife|hiplife|gqom|kwaito|bongo|coup[ée]|soukous|rumba|ndombolo|makossa|mbalax|genge|azonto|fuji|j[uù]j[uù]|"
                  r"african popular|african hip|naija|street|zouglou|kuduro|kizomba|maskandi|taarab|benga|dancehall|reggae|gospel|r&b|hip.hop|rap|pop", re.I)
NOT_MUSIC = re.compile(r"politician|actor|actress|footballer|soccer|athlete|comedian|mayor|presenter|journalist|businessperson|model|minister|president|writer|poet|painter", re.I)
NOT_GENRE = re.compile(r"\brock\b|metal|punk|classical|opera|country|afrikaans|jazz|folk|blues|orchestra|choral", re.I)
NAT_REGION = {"nigerian": "Naija", "ghanaian": "Ghana", "south african": "South Africa", "kenyan": "East Africa", "tanzanian": "East Africa", "ugandan": "East Africa",
              "rwandan": "East Africa", "ethiopian": "East Africa", "congolese": "Francophone Africa", "ivorian": "Francophone Africa", "cameroonian": "Francophone Africa",
              "senegalese": "Francophone Africa", "malian": "Francophone Africa", "beninese": "Francophone Africa", "togolese": "Francophone Africa", "gabonese": "Francophone Africa",
              "burkinabé": "Francophone Africa", "burkinabe": "Francophone Africa", "guinean": "Francophone Africa", "zimbabwean": "Africa", "zambian": "Africa", "malawian": "Africa",
              "angolan": "Africa", "mozambican": "Africa", "sierra leonean": "Africa", "liberian": "Africa", "motswana": "Africa", "namibian": "Africa"}
NAT = re.compile(r"\b(" + "|".join(sorted(NAT_REGION, key=len, reverse=True)) + r")\b", re.I)
MUSIC_DESC = re.compile(r"singer|rapper|musician|disc jockey|\bdj\b|record producer|band|songwriter|music group|duo|vocalist", re.I)

def genre_of(labels, region):
    g = " | ".join(labels).lower()
    for k, v in (("amapiano", "Amapiano"), ("afro house", "Afro-House"), ("gqom", "Afro-House"), ("bongo", "Bongo Flava"), ("coup", "Coupé-Décalé"),
                 ("rumba", "Rumba"), ("soukous", "Rumba"), ("ndombolo", "Rumba"), ("highlife", "Highlife"), ("hiplife", "Highlife"), ("fuji", "Fuji"),
                 ("afrobeats", "Afrobeats"), ("afrobeat", "Afrobeats"), ("gospel", "Gospel"), ("dancehall", "Dancehall"), ("reggae", "Reggae"),
                 ("hip hop", "Hip-Hop"), ("hip-hop", "Hip-Hop"), ("rap", "Hip-Hop"), ("r&b", "R&B"), ("rhythm and blues", "R&B")):
        if k in g: return v
    return {"Naija": "Afrobeats"}.get(region, "Afropop")

def sparql(q, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": q, "format": "json"}).encode(), headers=WD_UA)
            return json.loads(urllib.request.urlopen(req, timeout=60).read())["results"]["bindings"]
        except Exception as e:
            log("wikidata retry", i, e); time.sleep(4 + 4 * i)
    return []

def wd_country(qc):
    q = f"""SELECT ?item ?name ?sl ?desc (GROUP_CONCAT(DISTINCT ?yt;separator="|") AS ?yts) (GROUP_CONCAT(DISTINCT ?gl;separator="|") AS ?gs) WHERE {{
 {{ ?item wdt:P27 wd:{qc}; wdt:P106 ?o . VALUES ?o {{ {OCC} }} }} UNION {{ ?item wdt:P31 wd:Q215380; wdt:P495 wd:{qc} . }}
 ?item wdt:P2397 ?yt; wikibase:sitelinks ?sl; rdfs:label ?name FILTER(LANG(?name)="en")
 OPTIONAL {{ ?item schema:description ?desc FILTER(LANG(?desc)="en") }}
 OPTIONAL {{ ?item wdt:P136 ?g . ?g rdfs:label ?gl FILTER(LANG(?gl)="en") }}
 FILTER(?sl >= 3) }} GROUP BY ?item ?name ?sl ?desc"""
    out = []
    for b in sparql(q):
        g = lambda k: b.get(k, {}).get("value", "")
        genres = [x for x in g("gs").split("|") if x]; desc = g("desc")
        gtxt = " ".join(genres)
        if NOT_MUSIC.search(desc) and not MUSIC_DESC.search(desc.split(",")[0]): continue
        if genres and not AFRO.search(gtxt) and NOT_GENRE.search(gtxt): continue
        if not genres and not MUSIC_DESC.search(desc): continue
        if NOT_GENRE.search(desc): continue
        nat = NAT.search(desc)  # the description must call them an African musician (filters dual citizens known for other work)
        if not nat: continue
        out.append({"name": g("name"), "qid": g("item").rsplit("/", 1)[1], "sitelinks": int(g("sl") or 0), "yt": [x for x in g("yts").split("|") if x],
                    "wd_genres": genres, "region": NAT_REGION.get(nat.group(1).lower(), COUNTRIES[qc]), "desc": desc})
    return out

def wd_facts(qids):
    """Profile facts for a batch of Wikidata items (CC0)."""
    vals = " ".join("wd:" + q for q in qids)
    q = f"""SELECT ?item ?birthname ?bpl ?cl ?start ?gl ?lbl ?img ?am ?sp ?ig ?web ?sc ?mb ?tt WHERE {{ VALUES ?item {{ {vals} }}
 OPTIONAL{{?item wdt:P1477 ?birthname}} OPTIONAL{{?item wdt:P19 ?bp. ?bp rdfs:label ?bpl FILTER(LANG(?bpl)="en")}}
 OPTIONAL{{?item wdt:P27|wdt:P495 ?c. ?c rdfs:label ?cl FILTER(LANG(?cl)="en")}} OPTIONAL{{?item wdt:P2031|wdt:P571 ?start}}
 OPTIONAL{{?item wdt:P136 ?g. ?g rdfs:label ?gl FILTER(LANG(?gl)="en")}} OPTIONAL{{?item wdt:P264 ?lb. ?lb rdfs:label ?lbl FILTER(LANG(?lbl)="en")}}
 OPTIONAL{{?item wdt:P18 ?img}} OPTIONAL{{?item wdt:P13527 ?am}} OPTIONAL{{?item wdt:P1902 ?sp}} OPTIONAL{{?item wdt:P2003 ?ig}}
 OPTIONAL{{?item wdt:P856 ?web}} OPTIONAL{{?item wdt:P3040 ?sc}} OPTIONAL{{?item wdt:P434 ?mb}} OPTIONAL{{?item wdt:P7085 ?tt}} }}"""
    out = {}
    for b in sparql(q):
        g = lambda k: b.get(k, {}).get("value")
        x = out.setdefault(g("item").rsplit("/", 1)[1], {"countries": [], "genres": [], "labels": []})
        for k, f in (("countries", "cl"), ("genres", "gl"), ("labels", "lbl")):
            if g(f) and g(f) not in x[k]: x[k].append(g(f))
        for k, f in (("birth_name", "birthname"), ("birthplace", "bpl"), ("image", "img"), ("audiomack", "am"), ("spotify", "sp"), ("instagram", "ig"),
                     ("website", "web"), ("soundcloud", "sc"), ("musicbrainz", "mb"), ("tiktok", "tt")):
            if g(f) and not x.get(k): x[k] = g(f)
        if g("start") and (not x.get("start") or g("start") < x["start"]): x["start"] = g("start")
    return out

def commons_photo(file_url):
    """Freely licensed Commons photo only: returns (thumb url, credit dict) or (None, None)."""
    name = urllib.parse.unquote(file_url.rsplit("/", 1)[-1])
    u = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=440&titles="
         + urllib.parse.quote("File:" + name))
    try:
        d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=WD_UA), timeout=25).read())
        ii = next(iter(d["query"]["pages"].values()))["imageinfo"][0]; md = ii.get("extmetadata", {})
        lic = (md.get("LicenseShortName", {}).get("value") or "").strip()
        if not re.match(r"^(CC0|Public domain|PD|CC BY(-SA)? [0-9.]+|CC BY(-SA)?)", lic, re.I) or re.search(r"\bNC\b|\bND\b|fair use", lic, re.I): return None, None
        artist = re.sub(r"<[^>]+>", "", md.get("Artist", {}).get("value") or "Unknown").strip()[:120]
        return (ii.get("thumburl") or ii["url"]).split("?")[0], {"author": artist, "license": lic, "license_url": md.get("LicenseUrl", {}).get("value", ""),
                                                  "source": ii.get("descriptionurl", ""), "via": "Wikimedia Commons"}
    except Exception as e:
        log("commons", name, e); return None, None

def write_bio(name, f, desc, songs_titles):
    """Short bio written from facts (Wikidata, CC0). No Wikipedia text is copied."""
    who = re.sub(r"\s*\([^)]*\)", "", desc or "").strip()
    s = name + (f" (born {f['birth_name']})" if f.get("birth_name") and norm(f["birth_name"]) != norm(name) else "")
    s += f" is {('an ' if who[:1].lower() in 'aeiou' else 'a ') + who if who else 'a musician'}"
    if f.get("birthplace"): s += f" from {f['birthplace']}"
    s += "."
    if f.get("start", "")[:4].isdigit(): s += f" Active since {f['start'][:4]}."
    gs = [g for g in f.get("genres", []) if len(g) < 30][:3]
    if gs: s += " Music: " + ", ".join(gs) + "."
    if f.get("labels"): s += " Labels: " + ", ".join(f["labels"][:3]) + "."
    if songs_titles: s += " On Olificec: " + ", ".join(songs_titles[:3]) + "."
    return s[:600]

# ---------------- YouTube: official artist channel from search (emerging acts) ----------------
def yt_official_channel(name):
    try: h = get("https://www.youtube.com/results?search_query=" + urllib.parse.quote(name + " official music video"))
    except Exception as e: log("yt search", name, e); return None
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", h)
    if not m: return None
    def walk(o):
        if isinstance(o, dict):
            if "videoRenderer" in o: yield o["videoRenderer"]
            for v in o.values(): yield from walk(v)
        elif isinstance(o, list):
            for v in o: yield from walk(v)
    n, best = norm(name), None
    cnt = {}
    for v in walk(json.loads(m.group(1))):
        o = v.get("ownerText", {}).get("runs", [{}])[0]
        cid = o.get("navigationEndpoint", {}).get("browseEndpoint", {}).get("browseId")
        badges = [x.get("metadataBadgeRenderer", {}).get("style") for x in v.get("ownerBadges", [])]
        cn = norm(o.get("text", ""))
        if cid and "BADGE_STYLE_TYPE_VERIFIED_ARTIST" in badges and n and n in cn and len(cn) - len(n) <= 14:
            cnt[cid] = cnt.get(cid, 0) + 1
    return max(cnt, key=cnt.get) if cnt else None

# ---------------- Audiomack (official artist pages and embeds) ----------------
def am_get(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20).read().decode("utf-8", "ignore")
    except Exception: return ""

def am_unesc(s):
    s = s.replace('\\"', '"')
    try: return json.loads('"' + s + '"') if "\\u" in s else s
    except Exception: return s

def am_artist(slug):
    h = am_get("https://audiomack.com/" + slug)
    i = h.find('\\"url_slug\\":\\"%s\\"' % slug)
    if i < 0: return None
    win = h[max(0, i - 4000): i + 4000]
    v = re.search(r'\\"verified\\":\\"(\w*)\\"', win)
    names = [am_unesc(x) for x in re.findall(r'\\"name\\":\\"((?:[^"\\\\]|\\\\[^"])*)\\"', win)]
    songs = {}
    st = [m for m in re.finditer(r'\{\\"id\\":\\"\d+\\",\\"title\\":\\"((?:[^"\\\\]|\\\\[^"])*)\\"', h) if not re.search(r'(Album|Playlist)\\":$', h[m.start() - 14:m.start()])]
    for k, m in enumerate(st):
        end = st[k + 1].start() if k + 1 < len(st) else len(h)
        mm = re.search(r'\\"href\\":\\"/' + re.escape(slug) + r'/song/([a-z0-9-]+)\\"', h[m.end():end])
        if mm: songs.setdefault(am_unesc(m.group(1)), mm.group(1))
    return {"slug": slug, "verified": v.group(1) if v else "", "names": names, "songs": songs}

def am_find(name):
    n = norm(name); base = re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower())).strip("-")
    for c in dict.fromkeys([base, n, n + "music", n + "official", "official" + n, base + "-music", base + "-official", "its" + n, "iam" + n, "heis" + n, n + "ng", n + "1", n + "vevo", n + "tv"]):
        a = am_artist(c)
        if a and a["verified"] == "yes" and any(norm(x) == n or (n in norm(x) and len(norm(x)) - len(n) <= 8) for x in a["names"]): return a
        time.sleep(0.25)
    return None

def am_oembed(path):
    try: return json.loads(am_get("https://audiomack.com/oembed?format=json&url=" + urllib.parse.quote("https://audiomack.com/" + path)))
    except Exception: return None

def sc_oembed(url):
    try: return json.loads(get("https://soundcloud.com/oembed?format=json&url=" + urllib.parse.quote(url), 15))
    except Exception: return None

VARIANT = re.compile(r"remix|\blive\b|sped|slowed|instrumental|acoustic|\bedit\b|version|a cappella|acapella|karaoke|cover", re.I)
def am_match(title, am_songs):
    """Best official Audiomack track for a catalogue title: same base title, never a remix/live/sped-up variant the title does not name."""
    tb, full = tbase(title), norm(title)
    c = [(t, h) for t, h in am_songs.items() if tbase(t) == tb and bool(VARIANT.search(t + " " + h)) == bool(VARIANT.search(title))]
    c.sort(key=lambda x: (norm(x[0]) != full, len(x[1])))
    return c[0][1] if c else None

tbase = lambda t: norm(re.split(r"\s*[\(\[]|\s+(?:ft\.?|feat\.?|featuring)\s", str(t), flags=re.I)[0])

# ---------------- seeds ----------------
def refresh_seeds(cat, seeds, info, force=False):
    if not force and seeds.get("checked", "") > (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d"): return False
    by_q = {a["qid"]: a for a in seeds.get("artists", []) if a.get("qid")}
    by_n = {norm(a["name"]): a for a in seeds.get("artists", [])}
    with cf.ThreadPoolExecutor(3) as ex: rows = [r for lst in ex.map(wd_country, list(COUNTRIES)) for r in lst]
    log("wikidata candidates", len(rows))
    for r in rows:
        a = by_q.get(r["qid"]) or by_n.get(norm(r["name"]))
        if a:
            for k in ("qid", "sitelinks", "desc", "wd_genres"): a[k] = r[k]
            a["yt"] = list(dict.fromkeys(a.get("yt", []) + r["yt"]))
        else:
            r["genre"] = genre_of(r["wd_genres"], r["region"]); r["source"] = "wikidata"
            seeds.setdefault("artists", []).append(r); by_q[r["qid"]] = r; by_n[norm(r["name"])] = r
    # emerging: Audiomack chart artists + catalogue collaborators, only with an official artist channel on YouTube
    emerging = []
    for p in ("charts/afrobeats/songs/weekly", "charts/amapiano/songs/weekly", "recent/afrobeats/songs"):
        h = am_get("https://audiomack.com/" + p)
        emerging += [am_unesc(x) for x in re.findall(r'\\"artistName\\":\\"((?:[^"\\\\]|\\\\[^"])*)\\"', h)]
    for s in cat:
        m = re.search(r"\(feat\. ([^)]+)\)", s["title"])
        if m and s.get("region") in ("Naija", "Ghana", "South Africa", "East Africa", "Francophone Africa", "Africa"): emerging += re.split(r"\s*(?:,|&| and | x )\s*", m.group(1))
    cnt = {}
    for e in emerging:
        e = re.split(r"\s*(?:,|&|\(feat)", e.strip())[0].strip()
        if len(norm(e)) >= 5 and len(e) < 40 and norm(e) not in by_n and e.lower() not in ("audiomack africa", "audiomack hip-hop", "weekly 100 geo charts"): cnt[e] = cnt.get(e, 0) + 1
    tried = set(seeds.get("emerging_tried", []))
    for e, _ in sorted(cnt.items(), key=lambda x: -x[1])[:int(os.environ.get("OLF_EMERGING", "20"))]:
        if norm(e) in tried or over(): continue
        tried.add(norm(e)); cid = yt_official_channel(e)
        if cid:
            a = {"name": e, "qid": "", "sitelinks": 0, "yt": [cid], "region": "Africa", "genre": "Afrobeats", "source": "emerging", "emerging": True}
            seeds["artists"].append(a); by_n[norm(e)] = a; log("emerging seed", e, cid)
        time.sleep(1)
    seeds["emerging_tried"] = sorted(tried)
    # profile facts + photos (Wikidata CC0, Commons free licences only)
    need = [a for a in seeds["artists"] if a.get("qid") and not a.get("facts_checked")]
    for k in range(0, len(need), 25):
        if over(): break
        facts = wd_facts([a["qid"] for a in need[k:k + 25]])
        for a in need[k:k + 25]:
            f = facts.get(a["qid"], {}); a["facts"] = {x: f[x] for x in ("birth_name", "birthplace", "countries", "start", "genres", "labels") if f.get(x)}
            for x in ("audiomack", "spotify", "instagram", "website", "soundcloud", "musicbrainz", "tiktok", "image"):
                if f.get(x): a[x] = f[x]
            a["facts_checked"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    seeds["checked"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return True

def update_profiles(cat, seeds, info, max_photos=60):
    """artist-info.json: facts, own-written bio and a credited free photo for seed artists already in the catalogue. Hand-written entries are kept."""
    have = {}
    for s in cat:
        a = re.split(r"\s*(?:&|,)\s*", s["artist"])[0]; have.setdefault(a, []).append(s["title"])
    changed = 0; photos = 0
    for a in seeds.get("artists", []):
        if a["name"] not in have or not a.get("qid"): continue
        cur = info.get(a["name"])
        f = a.get("facts", {})
        if cur and not cur.get("auto"):  # hand-written bio stays; only add facts and a credited free photo when missing
            add = dict(cur)
            if f and not add.get("facts"): add["facts"], add["facts_source"], add["wikidata"] = f, "Wikidata (CC0)", "https://www.wikidata.org/wiki/" + a["qid"]
            if not add.get("photo") and a.get("image") and not a.get("photo_checked") and photos < max_photos:
                ph, cr = commons_photo(a["image"]); photos += 1; a["photo_checked"] = True
                if ph: add["photo"], add["photo_credit"] = ph, cr; a["photo"], a["photo_credit"] = ph, cr
            if add != cur: info[a["name"]] = add; changed += 1
            continue
        new = {"auto": True, "bio": write_bio(a["name"], f, a.get("desc", ""), have[a["name"]]), "facts": f, "wikidata": "https://www.wikidata.org/wiki/" + a["qid"],
               "facts_source": "Wikidata (CC0)"}
        links = {}
        if a.get("instagram"): links["Instagram"] = f"https://www.instagram.com/{a['instagram']}/"
        if a.get("spotify"): links["Spotify"] = f"https://open.spotify.com/artist/{a['spotify']}"
        if a.get("audiomack_slug"): links["Audiomack"] = f"https://audiomack.com/{a['audiomack_slug']}"
        if a.get("website", "").startswith("https://"): links["Official site"] = a["website"]
        if a.get("musicbrainz"): links["MusicBrainz"] = f"https://musicbrainz.org/artist/{a['musicbrainz']}"
        if links: new["links"] = links
        if cur and cur.get("photo"): new["photo"], new["photo_credit"] = cur["photo"], cur.get("photo_credit")
        elif a.get("image") and photos < max_photos and not a.get("photo_checked"):
            ph, cr = commons_photo(a["image"]); photos += 1; a["photo_checked"] = True
            if ph: new["photo"], new["photo_credit"] = ph, cr; a["photo"], a["photo_credit"] = ph, cr
        elif a.get("photo"): new["photo"], new["photo_credit"] = a["photo"], a.get("photo_credit")
        if cur != new: info[a["name"]] = new; changed += 1
    return changed

# ---------------- backfill from seed artists ----------------
def feed_entries(cid):
    out = []
    for pre in ("UULP", "UULF"):
        try: root = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?playlist_id={pre}{cid[2:]}"))
        except Exception: continue
        ch = root.findtext("a:author/a:name", "", NS)
        for e in root.findall("a:entry", NS):
            out.append({"vid": e.findtext("yt:videoId", "", NS), "title": e.findtext("a:title", "", NS), "pub": e.findtext("a:published", "", NS), "channel": ch, "cid": cid})
    return out

def chan_ok(name, ch):
    n, c = norm(name), norm(ch)
    return bool(n) and bool(c) and (n in c or c in n and len(c) >= 4 or (c.endswith("vevo") and c[:-4] and c[:-4] in n) or len(set(n) & set(c)) >= 0.8 * len(set(n)) and c[:3] == n[:3])

def backfill(cat, seeds, max_new):
    songs = cat["songs"]; added = []
    have_src = {s.get("src") for s in songs}
    have_key = {(norm(re.split(r"\s*(?:&|,)\s*", s["artist"])[0]), tbase(s["title"])) for s in songs}
    owners = {}
    for s in songs: owners.setdefault(tbase(s["title"]), []).append(s["artist"])
    count = {}
    for s in songs:
        for a in re.split(r"\s*(?:&|,)\s*", s["artist"]): count[norm(a)] = count.get(norm(a), 0) + 1
    order = sorted([a for a in seeds.get("artists", []) if a.get("yt") and not a.get("skip")],
                   key=lambda a: (count.get(norm(a["name"]), 0) >= 3, -(a.get("priority") or 0), -(a.get("sitelinks") or 0) if not a.get("emerging") else -9))
    now = datetime.now(timezone.utc)
    for a in order:
        if len(added) >= max_new or over(): break
        room = min(int(a.get("cap") or PER_ARTIST), 25) - count.get(norm(a["name"]), 0)  # cap: 15-20 for big artists, 25 for street-pop focus artists, 10 for small (seed-artists.json)
        if room <= 0: continue
        ents, seen = [], set()
        for cid in a["yt"][:2]:
            for e in feed_entries(cid):
                if e["vid"] not in seen: seen.add(e["vid"]); ents.append(e)
        ents = [e for e in ents if e["vid"] not in have_src and OFFICIAL.search(e["title"]) and not SKIP.search(e["title"]) and chan_ok(a["name"], e["channel"])]
        with cf.ThreadPoolExecutor(6) as ex: oes = dict(zip([e["vid"] for e in ents[:room * 2 + 4]], ex.map(lambda e: oembed(e["vid"]), ents[:room * 2 + 4])))
        for e in ents[:room * 2 + 4]:
            if room <= 0 or len(added) >= max_new: break
            oe = oes.get(e["vid"])
            if not oe or norm(oe.get("author_name", "")) != norm(e["channel"]): continue
            t = clean_title(oe.get("title") or e["title"], a["name"])
            if len(t) < 2: continue
            k = (norm(a["name"]), tbase(t))
            if k in have_key or any(norm(re.split(r"\s*(?:&|,)\s*", o)[0]) in norm(e["title"]) for o in owners.get(tbase(t), [])): continue
            rank = max([s.get("rank", 0) for s in songs] + [100]) + 1
            s = {"artist": a["name"], "title": t, "genre": a.get("genre") or "Afrobeats", "region": a.get("region") or "Africa",
                 "year": int(e["pub"][:4]) if e["pub"][:4].isdigit() else now.year, "kind": "youtube", "src": e["vid"], "channel": oe["author_name"],
                 "channel_url": oe.get("author_url") or f"https://www.youtube.com/channel/{e['cid']}", "cover": f"https://i.ytimg.com/vi/{e['vid']}/hqdefault.jpg",
                 "desc": "", "links": {"YouTube": f"https://www.youtube.com/watch?v={e['vid']}"}, "origin": "curated", "promote": False, "featured": False,
                 "download": "", "rank": rank, "auto": True, "found": now.strftime("%Y-%m-%d"), "seed": "wikidata" if a.get("qid") else a.get("source", "seed")}
            songs.append(s); added.append(s); have_src.add(e["vid"]); have_key.add(k); owners.setdefault(tbase(t), []).append(a["name"])
            count[norm(a["name"])] = count.get(norm(a["name"]), 0) + 1; room -= 1
        log("backfill", a["name"], count.get(norm(a["name"]), 0))
    return added

# ---------------- official audio embeds ----------------
def find_audio(cat, seeds, max_checks):
    songs = cat["songs"]; by_n = {norm(a["name"]): a for a in seeds.get("artists", [])}
    todo = [s for s in songs if s.get("origin") == "curated" and not s.get("audio") and s.get("audio_checked", "") < (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")]
    found, checks, probes = 0, 0, 0
    pages = {}
    for s in todo:
        if checks >= max_checks or over(): break
        main = re.split(r"\s*(?:&|,)\s*", s["artist"])[0]
        a = by_n.get(norm(main))
        if a is None:
            a = {"name": main, "source": "catalogue"}; seeds.setdefault("artists", []).append(a); by_n[norm(main)] = a
        if "audiomack_slug" not in a and probes < AM_FIND_MAX:
            probes += 1
            hit = am_find(main) if not a.get("audiomack") else am_artist(a["audiomack"])
            a["audiomack_slug"] = hit["slug"] if hit and hit.get("verified") == "yes" else ""
            if hit: pages[hit["slug"]] = hit
        slug = a.get("audiomack_slug")
        got = None
        if slug:
            if slug not in pages: pages[slug] = am_artist(slug) or {"songs": {}}
            href = am_match(s["title"], pages[slug]["songs"])
            if href:
                checks += 1; oe = am_oembed(f"{slug}/song/{href}")
                if oe and oe.get("status") == 1 and str(oe.get("author_url", "")).rstrip("/") == f"https://audiomack.com/{slug}":
                    got = {"kind": "audiomack", "src": f"{slug}/{href}", "url": f"https://audiomack.com/{slug}/song/{href}", "cover": oe.get("thumbnail_url", ""), "via": "Audiomack (official artist page)"}
        if not got and a.get("soundcloud"):
            u = f"https://soundcloud.com/{a['soundcloud']}/{re.sub(r'-{2,}', '-', re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', re.split(r'\s*[\(\[]', s['title'])[0]).encode('ascii', 'ignore').decode().lower())).strip('-')}"
            checks += 1; oe = sc_oembed(u)
            if oe and str(oe.get("author_url", "")).rstrip("/").lower() == f"https://soundcloud.com/{a['soundcloud']}".lower():
                got = {"kind": "soundcloud", "src": u, "url": u, "cover": oe.get("thumbnail_url", ""), "via": "SoundCloud (official artist account)"}
        if got: s["audio"] = got; found += 1; s.pop("audio_checked", None)
        elif slug or a.get("soundcloud") or a.get("audiomack_slug") == "": s["audio_checked"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log("audio", found, "found,", checks, "checks,", probes, "Audiomack artist probes")
    return found

def main_v2():
    phases = os.environ.get("OLF_PHASES", "new,seeds,backfill,audio").split(",")
    cat_p = P("data", "catalog.json"); seed_p = P("data", "seed-artists.json"); info_p = P("data", "artist-info.json")
    try: seeds = json.load(open(seed_p, encoding="utf-8"))
    except Exception: seeds = {"artists": []}
    seeds["_note"] = ("Seed artists for the catalogue auto-pilot. Sources: Wikidata (CC0; official YouTube channel ids P2397, Audiomack P13527, SoundCloud P3040, "
                      "Spotify, Instagram, website, MusicBrainz) and emerging acts with an official artist channel on YouTube. Songs are only taken from these official channels.")
    info = json.load(open(info_p, encoding="utf-8"))
    if "new" in phases: main()  # new releases from channels already in the catalogue (unchanged v1 path)
    cat = json.load(open(cat_p, encoding="utf-8"))
    if "seeds" in phases:
        try: refresh_seeds(cat["songs"], seeds, info, force=bool(os.environ.get("OLF_SEED_REFRESH")))
        except Exception as e: log("seeds", e)
    added = backfill(cat, seeds, int(os.environ.get("OLF_BACKFILL", "60"))) if "backfill" in phases else []
    found = find_audio(cat, seeds, AUDIO_MAX) if "audio" in phases else 0
    nprof = update_profiles(cat["songs"], seeds, info, int(os.environ.get("OLF_PHOTOS", "60"))) if "seeds" in phases or "profiles" in phases else 0
    json.dump(cat, open(cat_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    seeds["artists"].sort(key=lambda a: (-(a.get("sitelinks") or 0), a["name"].lower()))
    json.dump(seeds, open(seed_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(info, open(info_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    au = sum(1 for s in cat["songs"] if s.get("audio") or s.get("kind") == "audio")
    print(f"backfill_added={len(added)} audio_found={found} profiles={nprof} total_songs={len(cat['songs'])} with_audio={au} seeds={len(seeds['artists'])}")

if __name__ == "__main__":
    main_v2()
