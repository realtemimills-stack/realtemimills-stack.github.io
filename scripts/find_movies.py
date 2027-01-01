#!/usr/bin/env python3
"""Olificec Movies: finds free, legal films and writes data/movies.json.

Two sections, and nothing else:
  1. "free" (Watch + Download): films whose licence allows both, i.e. public domain or Creative Commons
     without a NonCommercial clause. Sources:
       - Internet Archive curated film collections (feature_films and its sub-collections, silent_films, prelinger).
         The item's licenseurl field must say public domain / CC0 / CC BY / CC BY-SA / CC BY-ND, and the claim has to be
         believable: public-domain claims only for films from 1931 or earlier (US public domain by age as of 2027),
         or pre-1978 films in feature_films uploaded before 2016 (the long-standing public-domain film list);
         Creative Commons claims only for films from 1995 on (an old studio film cannot carry a CC licence).
         Community uploads (opensource_movies, YouTube mirrors, etc.) are never used: their licence claims are unreliable.
       - Wikimedia Commons video files linked from a Wikidata film item (P10). Commons vets every file's licence;
         we re-read it (LicenseShortName) and accept only public domain, CC0, CC BY, CC BY-SA.
     Play = archive.org/embed/ID or the Commons embed player. Download = the file's own URL on archive.org or
     upload.wikimedia.org. No video is ever copied into this repo.
  2. "yt" (Watch online only): full films posted by the studio/distributor/producer on its own VERIFIED YouTube
     channel (data/movie-channels.json). Each video is checked: channel still verified, video on that channel
     (watch page channelId), embeddable (oEmbed 200 + playableInEmbed), 45+ minutes, not a trailer/clip.
     No download button, per YouTube's terms.

usage: find_movies.py            weekly run: add new films (OLF_MOV_NEW per source), re-check YouTube films
       find_movies.py --init     first fill (about 200 free films + up to OLF_YT_PER channel films each)
Free: public APIs only (archive.org advancedsearch/metadata, Wikidata SPARQL, Commons API, YouTube public pages).
"""
import json, os, re, sys, time, html, unicodedata, urllib.request, urllib.parse
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
OUT = P("data", "movies.json")
INIT = "--init" in sys.argv
NEW_PER_SOURCE = int(os.environ.get("OLF_MOV_NEW", "8"))
YT_PER = int(os.environ.get("OLF_YT_PER", "10" if INIT else "3"))
FREE_TARGET = int(os.environ.get("OLF_FREE_TARGET", "320"))
BUDGET = int(os.environ.get("OLF_MOV_BUDGET", "1500"))
T0 = time.time()
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
UA = {"User-Agent": "OlificecMovies/1.0 (https://olificec.dpdns.org; ogmakeway@gmail.com)"}
YUA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
       "Accept-Language": "en-US,en;q=0.9", "Cookie": "CONSENT=YES+1"}
log = lambda *a: print(*a, file=sys.stderr, flush=True)

def get(u, t=40, headers=None):
    return urllib.request.urlopen(urllib.request.Request(u, headers=headers or UA), timeout=t).read().decode("utf-8", "ignore")

def getj(u, t=40, headers=None, tries=3):
    for i in range(tries):
        try: return json.loads(get(u, t, headers))
        except Exception as e:
            if i == tries - 1: log("get failed", u[:120], e); return None
            time.sleep(2 + 3 * i)

def slugify(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:70] or "film"

def tkey(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)|\[.*?\]", "", s)
    s = re.sub(r"\b(the|a|an|full movie|restored|colori[sz]ed|hd|1080p|720p|ipod|mp4)\b", "", s)
    return re.sub(r"[^a-z0-9]+", "", s)

def plain(t, n=600):
    t = html.unescape(re.sub(r"<[^>]+>", " ", str(t or "")))
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > n: t = t[:n].rsplit(" ", 1)[0] + "…"
    return t

BAD = re.compile(r"\b(sex|sexy|nud(e|ist|ity)|naked|erotic|topless|strip(per|tease)|porn|xxx|burlesque|lesbian|booty|hooker|orgy|bikini|nympho|"
                 r"trailer|teaser|preview|episodes?|season \d|compilation|collection|double feature|newsreel|commercials?|blooper|outtakes|"
                 r"reel \d|part (ii|iii|iv|2|3|4)\b|disc \d)", re.I)
SKIP_COLL = {"opensource_movies", "community", "mirrortube", "social-media-video", "deemphasize", "fringe", "podcasts-video",
             "youtube_mirror", "tvarchive", "television", "classic_tv", "movie_trailers", "movie_trailers_picfixer"}

def load():
    try: return json.load(open(OUT, encoding="utf-8"))
    except Exception: return {"updated": "", "films": []}

def save(d):
    d["updated"] = TODAY
    d["films"].sort(key=lambda f: (f["sec"] != "free", -(f.get("pop") or 0), f["title"].lower()))
    json.dump(d, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    open(OUT, "a").write("\n")

def block():
    try: b = json.load(open(P("data", "movie-blocklist.json"), encoding="utf-8"))
    except Exception: b = {}
    return set(b.get("ids", [])), {tkey(x) for x in b.get("titles", [])}

# ---------------------------------------------------------------- licences
def lic_label(url_or_name):
    u = str(url_or_name or "").lower()
    if "zero" in u or "cc0" in u: return "CC0 (public domain)"
    if "publicdomain" in u or "public domain" in u or u.startswith("pd"): return "Public domain"
    m = re.search(r"(by(?:-sa|-nd)?)[/ -]?(\d\.\d)?", u.replace("licenses/", "").replace("cc ", "").replace("cc-", ""))
    if "by" in u and "nc" not in u and m: return ("CC " + m.group(1).upper() + (" " + m.group(2) if m.group(2) else "")).strip()
    return ""

def ia_lic_ok(lic, year, added, colls):
    l = (lic or "").lower()
    if not l or "nc" in l.replace("publicdomain", "").replace("licenses", ""): return False  # no NonCommercial licences
    pd = "publicdomain" in l or "/zero/" in l
    cc = bool(re.search(r"licenses/by(-sa|-nd)?/", l))
    if pd:
        if year and year <= 1931: return True
        return bool(year and year <= 1977 and "feature_films" in colls and added and added < "2016")
    if cc: return bool(year and year >= 1995)
    return False

LANGS = {"eng": "English", "en": "English", "fre": "French", "fra": "French", "fr": "French", "spa": "Spanish", "es": "Spanish", "ger": "German", "deu": "German",
         "ita": "Italian", "rus": "Russian", "jpn": "Japanese", "por": "Portuguese", "hin": "Hindi", "chi": "Chinese", "zho": "Chinese", "swe": "Swedish",
         "ara": "Arabic", "yor": "Yoruba", "kor": "Korean", "dut": "Dutch", "nld": "Dutch", "pol": "Polish", "tur": "Turkish", "hau": "Hausa", "ibo": "Igbo", "swa": "Swahili"}
def lang_name(v):
    v = str(v or "").strip()
    if not v: return "English"
    v = LANGS.get(v.lower(), v)
    v = re.split(r"\s*(?:,|/|\(|\bwith\b|;)", v, maxsplit=1, flags=re.I)[0]
    v = re.sub(r"\s*(language|version.*)$", "", v, flags=re.I).strip()
    v = {"mandarin chinese": "Chinese", "standard chinese": "Chinese", "mandarin": "Chinese", "swe": "Swedish", "bangla": "Bengali"}.get(v.lower(), v)
    v = LANGS.get(v.lower(), v)
    if v.lower() in ("british english", "american english"): v = "English"
    return v[:1].upper() + v[1:]

def year_of(*vals):
    for v in vals:
        m = re.search(r"\b(18[89]\d|19\d\d|20[0-2]\d)\b", str(v or ""))
        if m: return int(m.group(1))
    return None

def secs(v):
    v = str(v or "").strip()
    if not v: return 0
    try:
        if ":" in v:
            p = [float(x) for x in re.split(r"[:.]", v) if x != ""][:3]
            if len(p) == 3: return int(p[0] * 3600 + p[1] * 60 + p[2]) if p[0] < 10 else int(p[0] * 60 + p[1])
            if len(p) == 2: return int(p[0] * 60 + p[1])
        return int(float(v))
    except Exception:
        m = re.search(r"(\d+)\s*min", v)
        return int(m.group(1)) * 60 if m else 0

# ---------------------------------------------------------------- genres
COLL_G = {"Comedy_Films": "Comedy", "Film_Noir": "Film Noir", "SciFi_Horror": "Sci-Fi & Horror", "silent_films": "Silent",
          "Sci-Fi_Horror": "Sci-Fi & Horror", "feature_films_picfixer": "", "prelinger": "Documentary", "animationandcartoons": "Animation",
          "classic_cartoons": "Animation", "Western_Films": "Western", "westerns": "Western"}
KW_G = [("Music", r"\bmusic(al)?\b|\bjazz|\bblues\b|\bswing\b|concert|rock.?n.?roll|hi.de.ho|\bopera\b|calypso|rumba|afrobeat|highlife|big band|songwriter"),
        ("Black cinema", r"harlem|race film|micheaux|black cast|all.black|african.american|bronze buckaroo|cab calloway|louis jordan|herb jeffries"),
        ("African", r"\bafrica\b|\bafrica(n)?(?! ?.?american)\b|nigeria|nollywood|ghana|kenya|congo|senegal|ethiopia|egypt|morocco|algeria|algiers|tunisia|sudan|zulu|rhodesia|somali|cameroon|uganda|tanzania|kilimanjaro|sahara"),
        ("Documentary", r"documentary|newsreel|history of|story of the"),
        ("Western", r"western|cowboy|outlaw|sheriff|range\b|frontier"),
        ("Sci-Fi & Horror", r"horror|sci.?fi|science fiction|monster|zombie|vampire|ghost|haunted|space|martian|alien|creature|terror"),
        ("Comedy", r"comedy|comedies|slapstick|chaplin|keaton|laurel|stooges|marx"),
        ("Crime & Mystery", r"crime|mystery|detective|noir|murder|gangster|sherlock|thriller"),
        ("Adventure", r"adventure|jungle|tarzan|pirate|swashbuckl|safari"),
        ("Romance", r"romance|romantic|love story|love\b|marriage|wedding|bride"),
        ("Drama", r"drama|melodrama"),
        ("Family", r"family|children|kids|fairy tale|christmas|santa")]

def nice_title(t):
    t = re.sub(r"\{[^}]*\}|\b\d{1,2}:\d\d:\d\d\b|\biPod( version)?\b|\bHD\b|,?\s*\b(19|20)\d\d\b,?\s*(film|movie)?\s*$", "", t, flags=re.I)
    t = re.sub(r"\s*[-–]\s*(john wayne|full movie|restored|colori[sz]ed)\b.*$", "", t, flags=re.I)
    t = re.sub(r"\s+(part 1)\.?\s*$", "", re.sub(r"\s+", " ", t).strip(" .-–,"), flags=re.I)
    m = re.match(r"^(.*), (The|A|An)$", t)
    return (m.group(2) + " " + m.group(1)) if m else t

def genres_of(text, colls=()):
    g = []
    for c in colls:
        x = COLL_G.get(c)
        if x and x not in g: g.append(x)
    t = str(text or "").lower()
    for name, rx in KW_G:
        if name not in g and re.search(rx, t): g.append(name)
    return g[:4] or ["Drama"]

# ---------------------------------------------------------------- Internet Archive
IA_FL = ["identifier", "title", "year", "date", "licenseurl", "downloads", "collection", "subject", "addeddate", "runtime", "description"]
def ia_search(q, rows=300, sort="downloads desc"):
    u = ("https://archive.org/advancedsearch.php?q=" + urllib.parse.quote(q) + "".join("&fl[]=" + f for f in IA_FL)
         + "&sort[]=" + urllib.parse.quote(sort) + f"&rows={rows}&page=1&output=json")
    d = getj(u, 60)
    return (d or {}).get("response", {}).get("docs", [])

VIDEO_FMT = ["h.264", "MPEG4", "512Kb MPEG4", "h.264 IA", "h.264 HD", "HiRes MPEG4"]
def ia_pick_file(files):
    best = None
    for f in files:
        name, fmt = f.get("name", ""), f.get("format", "")
        if not name.lower().endswith((".mp4", ".m4v")) or fmt not in VIDEO_FMT: continue
        size = int(f.get("size") or 0)
        rank = (VIDEO_FMT.index(fmt) if fmt in VIDEO_FMT else 9, size)
        if size and size > 4_000_000_000: continue
        if best is None or rank < best[0]: best = (rank, f)
    return best[1] if best else None

def ia_item(doc, bucket):
    iid = doc["identifier"]
    md = getj("https://archive.org/metadata/" + urllib.parse.quote(iid), 40)
    if not md or md.get("is_dark") or not md.get("files"): return None
    m = md.get("metadata", {})
    if str(m.get("access-restricted-item", "")).lower() == "true": return None
    lic = m.get("licenseurl") or doc.get("licenseurl") or ""
    colls = m.get("collection") or doc.get("collection") or []
    if isinstance(colls, str): colls = [colls]
    year = year_of(m.get("year"), m.get("date"), doc.get("year"), m.get("title"))
    if not ia_lic_ok(lic, year, str(m.get("addeddate") or doc.get("addeddate") or ""), colls): return None
    f = ia_pick_file(md["files"])
    if not f: return None
    dur = secs(f.get("length")) or secs(m.get("runtime"))
    title = re.sub(r"\s*\((19|20)\d\d\)\s*$", "", plain(m.get("title") or iid, 140)).strip()
    title = nice_title(title)
    subj = m.get("subject") or []
    if isinstance(subj, str): subj = [subj]
    desc = plain(m.get("description"), 700)
    lang = m.get("language") or ""
    if isinstance(lang, list): lang = lang[0] if lang else ""
    subs = [{"name": x["name"], "lang": (x["name"].rsplit(".", 2)[-2] if x["name"].count(".") >= 2 else "")[:12]}
            for x in md["files"] if x.get("name", "").lower().endswith((".srt", ".vtt"))][:6]
    return {"id": "ia:" + iid, "lang": lang_name(lang), "subs": subs, "sec": "free", "src": "ia", "ia": iid, "title": title, "year": year, "dur": dur,
            "lic": lic_label(lic), "lic_url": lic, "file": f["name"], "size": int(f.get("size") or 0),
            "desc": desc, "genres": genres_of(" ".join([title, desc, " ".join(subj), bucket]), colls),
            "thumb": "https://archive.org/services/img/" + iid, "pop": int(doc.get("downloads") or 0),
            "source": "https://archive.org/details/" + iid, "bucket": bucket, "added": TODAY}

IA_BUCKETS = [  # (label, query, minimum minutes, how many to take on --init)
    ("African", "collection:(feature_films) AND licenseurl:* AND (subject:(africa OR african OR nigeria OR egypt OR morocco OR algeria OR tunisia OR congo OR kenya OR zulu) OR title:(africa OR african OR algeria OR tunisian OR congo OR zanzibar OR sahara))", 15, 30),
    ("Black cinema", "collection:(feature_films OR silent_films) AND licenseurl:* AND (subject:(\"race film\" OR \"black cast\" OR \"african american\" OR micheaux OR harlem OR \"all-black\") OR title:(harlem OR bronze))", 15, 30),
    ("Music", "collection:(feature_films) AND licenseurl:* AND (subject:(music OR musical OR jazz OR blues OR swing OR concert OR calypso OR opera) OR title:(rhythm OR swing OR jazz OR blues OR melody OR song))", 40, 45),
    ("Documentary", "collection:(feature_films OR prelinger) AND licenseurl:* AND subject:(documentary)", 40, 15),
    ("World", "collection:(feature_films OR silent_films) AND licenseurl:* AND language:(fre OR french OR spa OR spanish OR ger OR german OR ita OR italian OR rus OR russian OR jpn OR japanese OR por OR portuguese OR hin OR hindi OR chi OR chinese OR kor OR korean OR ara OR arabic OR swe OR dut OR pol OR tur)", 45, 60),
    ("Classic", "collection:(feature_films) AND licenseurl:* AND mediatype:(movies)", 55, 400),
]

def ia_run(films, have_ids, have_keys, blk_ids, blk_keys, limit_total, per_bucket_new):
    added = 0
    for label, q, min_min, take in IA_BUCKETS:
        n_b = 0
        cap = (take - sum(f.get("bucket") == label for f in films)) if INIT else per_bucket_new
        docs = ia_search(q, 400 if label == "Classic" else 250)
        log("IA", label, len(docs), "candidates")
        for doc in docs:
            if time.time() - T0 > BUDGET or added >= limit_total or n_b >= cap: break
            iid = doc["identifier"]
            colls = doc.get("collection") or []
            if isinstance(colls, str): colls = [colls]
            title = str(doc.get("title") or "")
            if "ia:" + iid in have_ids or iid in blk_ids or iid.startswith("youtube-") or set(colls) & SKIP_COLL: continue
            if BAD.search(title) or BAD.search(" ".join(doc.get("subject") or []) if isinstance(doc.get("subject"), list) else str(doc.get("subject") or "")): continue
            k = tkey(title)
            if not k or k in have_keys or k in blk_keys: continue
            it = ia_item(doc, label)
            if not it: continue
            if it["dur"] and it["dur"] < min_min * 60: continue
            if not it["dur"] and label == "Classic": continue
            if BAD.search(it["desc"][:300]) and re.search(r"sex|nud|naked|erotic|porn", it["desc"], re.I): continue
            if label != "Classic" and label not in it["genres"]: it["genres"].insert(0, label)
            films.append(it); have_ids.add(it["id"]); have_keys.add(k); added += 1; n_b += 1
            log("  +", label, it["title"], it["year"], it["lic"])
    return added

# ---------------------------------------------------------------- Wikimedia Commons (via Wikidata P10)
AFRICA_Q = "wd:Q15"
def sparql(q):
    d = getj("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q), 90)
    return (d or {}).get("results", {}).get("bindings", [])

def commons_info(fname):
    u = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url|size|mediatype|extmetadata|metadata"
         "&iiurlwidth=640&titles=" + urllib.parse.quote("File:" + fname))
    d = getj(u, 40)
    if not d: return None
    for p in d.get("query", {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [None])[0]
        if ii: return ii
    return None

def commons_lic_ok(name):
    n = str(name or "").lower()
    if "nc" in re.sub(r"[^a-z]", " ", n).split() or "-nc" in n: return False
    return bool(n.startswith("public domain") or n.startswith("pd") or "cc0" in n or re.match(r"cc[- ]by(-sa)?[- ]\d", n) or n in ("cc by", "cc by-sa"))

def commons_run(films, have_ids, have_keys, blk_keys, limit):
    q = """SELECT ?item ?itemLabel ?video ?year ?desc ?africa (GROUP_CONCAT(DISTINCT ?gl; separator="|") AS ?genres) WHERE {
      ?item wdt:P31/wdt:P279* wd:Q11424; wdt:P10 ?video.
      OPTIONAL { ?item wdt:P577 ?d. BIND(YEAR(?d) AS ?year) }
      OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc)="en") }
      OPTIONAL { ?item wdt:P495 ?c. ?c wdt:P30 wd:Q15. BIND("1" AS ?africa) }
      OPTIONAL { ?item wdt:P136 ?g. ?g rdfs:label ?gl FILTER(LANG(?gl)="en") }
      OPTIONAL { ?item wdt:P364 ?l. ?l rdfs:label ?ll FILTER(LANG(?ll)="en") }
      OPTIONAL { ?item wdt:P161 ?c. ?c rdfs:label ?cl FILTER(LANG(?cl)="en") }
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en,fr,es,de,it,ru,ja,zh,ar,pt,hi,ko". }
    } GROUP BY ?item ?itemLabel ?video ?year ?desc ?africa LIMIT 4000"""
    q = q.replace("?africa (GROUP_CONCAT", "?africa (SAMPLE(?ll) AS ?lang) (GROUP_CONCAT(DISTINCT ?cl; separator=\"|\") AS ?cast) (GROUP_CONCAT")
    rows = sparql(q)
    log("Commons/Wikidata", len(rows), "film videos")
    rows.sort(key=lambda r: (r.get("africa", {}).get("value") != "1", r.get("lang", {}).get("value", "English") in ("English", "silent film", ""), r.get("itemLabel", {}).get("value", "")))
    added, seen_items = 0, set()
    for r in rows:
        if time.time() - T0 > BUDGET or added >= limit: break
        qid = r["item"]["value"].rsplit("/", 1)[-1]
        if qid in seen_items: continue
        title = r.get("itemLabel", {}).get("value", "")
        if not title or re.match(r"^Q\d+$", title) or BAD.search(title): continue
        k = tkey(title)
        if "wd:" + qid in have_ids or k in have_keys or k in blk_keys: continue
        africa = r.get("africa", {}).get("value") == "1"
        fname = urllib.parse.unquote(r["video"]["value"].rsplit("/", 1)[-1])
        ii = commons_info(fname)
        if not ii: continue
        em = ii.get("extmetadata", {})
        lic = (em.get("LicenseShortName") or {}).get("value", "")
        if not commons_lic_ok(lic): log("  commons licence refused", fname, lic); continue
        dur = 0
        for mm in ii.get("metadata") or []:
            if mm.get("name") in ("length", "playtime_seconds", "duration"):
                try: dur = int(float(mm.get("value")))
                except Exception: pass
        if dur < (15 if africa else 40) * 60: continue
        year = int(r["year"]["value"]) if r.get("year") else year_of(fname)
        if lic_label(lic) in ("Public domain", "CC0 (public domain)") and "cc0" not in lic.lower() and (not year or year > 1963): continue  # PD claims only for older films
        gl = [g for g in r.get("genres", {}).get("value", "").split("|") if g]
        desc = plain(r.get("desc", {}).get("value", "") or (em.get("ImageDescription") or {}).get("value", ""), 700)
        gens = genres_of(" ".join([title, desc, " ".join(gl)] + (["africa"] if africa else [])))
        if africa and "African" not in gens: gens.insert(0, "African")
        cast = [c for c in r.get("cast", {}).get("value", "").split("|") if c][:5]
        it = {"id": "wd:" + qid, "sec": "free", "src": "commons", "wd": qid, "lang": lang_name(r.get("lang", {}).get("value", "")), "cast": cast, "commons": fname, "title": plain(title, 140), "year": year,
              "dur": dur, "lic": lic_label(lic) or lic, "lic_url": (em.get("LicenseUrl") or {}).get("value", "") or "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(fname),
              "file_url": ii.get("url"), "size": int(ii.get("size") or 0), "desc": desc, "genres": gens[:4],
              "thumb": ii.get("thumburl") or "", "pop": 0, "source": "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(fname.replace(" ", "_")),
              "bucket": "African" if africa else "Commons", "added": TODAY}
        films.append(it); have_ids.add(it["id"]); have_keys.add(k); seen_items.add(qid); added += 1
        log("  + commons", title, year, it["lic"], "africa" if africa else "")
    return added

# ---------------------------------------------------------------- YouTube (official verified channels, watch only)
YT_BAD = re.compile(r"trailer|teaser|preview|behind the scenes|\bbts\b|interview|reaction|skit|comedy skit|episode|\bep\.? ?\d|season|series|"
                    r"#shorts|\bshorts?\b|highlights|recap|premiere night|red carpet|compilation|music video|official video|lyric|live stream|podcast|vlog|prayer", re.I)
YT_FULL = re.compile(r"full movie|full film|pel[ií]cula completa|filme completo|film complet|hindi movie|bollywood|tamil movie|telugu movie|latest .*movie|nollywood|yoruba movie|nigerian movie|ghana(ian)? movie|african movie|movie 20\d\d|film 20\d\d|\bmovie\b", re.I)

def yt_initial(h):
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", h)
    return json.loads(m.group(1)) if m else {}

def yt_player(h):
    m = re.search(r"var ytInitialPlayerResponse = (\{.*?\});(?:var|</script>)", h)
    try: return json.loads(m.group(1)) if m else {}
    except Exception: return {}

def yt_channel(cid):
    """-> (verified, name, handle_url, [(vid, title, seconds)])"""
    h = get(f"https://www.youtube.com/channel/{cid}/videos", 40, YUA)
    d = yt_initial(h)
    hdr = json.dumps(d.get("header", {}))
    ver = ', Verified"' in hdr or "BADGE_STYLE_TYPE_VERIFIED" in hdr
    name = (re.search(r'<meta property="og:title" content="([^"]+)"', h) or re.search(r'"title":"([^"]+)"', h))
    handle = re.search(r'"vanityChannelUrl":"([^"]+)"', h)
    vids = []
    def walk(o):
        if isinstance(o, dict):
            lv = o.get("lockupViewModel")
            if lv and lv.get("contentType", "LOCKUP_CONTENT_TYPE_VIDEO") == "LOCKUP_CONTENT_TYPE_VIDEO" and lv.get("contentId"):
                s = json.dumps(lv)
                t = (((lv.get("metadata") or {}).get("lockupMetadataViewModel") or {}).get("title") or {}).get("content", "")
                dm = re.search(r'"text": "((?:\d+:)?\d+:\d\d)"', s)
                vids.append((lv["contentId"], t, secs(dm.group(1)) if dm else 0))
            vr = o.get("videoRenderer")
            if vr and vr.get("videoId"):
                vids.append((vr["videoId"], ((vr.get("title") or {}).get("runs") or [{}])[0].get("text", ""), secs((vr.get("lengthText") or {}).get("simpleText"))))
            for x in o.values(): walk(x)
        elif isinstance(o, list):
            for x in o: walk(x)
    walk(d)
    return ver, html.unescape(name.group(1)) if name else cid, (handle.group(1).replace("http://", "https://") if handle else ""), vids

def yt_oembed(vid):
    try: return json.loads(get(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json", 20, YUA))
    except Exception: return None

def yt_watch(vid):
    try:
        pr = yt_player(get(f"https://www.youtube.com/watch?v={vid}&hl=en", 40, YUA))
    except Exception: return None
    vd, ps = pr.get("videoDetails", {}), pr.get("playabilityStatus", {})
    mf = (pr.get("microformat") or {}).get("playerMicroformatRenderer", {})
    return {"cid": vd.get("channelId"), "secs": int(vd.get("lengthSeconds") or 0), "desc": vd.get("shortDescription", ""),
            "ok": ps.get("status") == "OK", "embed": bool(ps.get("playableInEmbed", True)), "live": bool(vd.get("isLiveContent")),
            "date": (mf.get("publishDate") or mf.get("uploadDate") or "")[:10], "family": mf.get("isFamilySafe", True),
            "views": int(vd.get("viewCount") or 0), "author": vd.get("author", "")}

WATCH_OK = [True]
def yt_feed(cid):
    """Public RSS: description, date and views of the channel's latest 15 uploads."""
    out = {}
    try: x = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}", 30, YUA)
    except Exception: return out
    for e in re.findall(r"<entry>(.*?)</entry>", x, re.S):
        v = re.search(r"<yt:videoId>([^<]+)", e)
        if not v: continue
        dt = re.search(r"<published>(\d{4}-\d\d-\d\d)", e); ds = re.search(r"<media:description>(.*?)</media:description>", e, re.S)
        vw = re.search(r'views="(\d+)"', e)
        out[v.group(1)] = {"date": dt.group(1) if dt else "", "desc": html.unescape(ds.group(1)) if ds else "", "views": int(vw.group(1)) if vw else 0}
    return out

def yt_split_title(t):
    """'여고졸업반 (1975) / Graduating School Girls (Yeogojol-eobban)' -> ('Graduating School Girls', '여고졸업반')."""
    m = re.match(r"^\s*(?:KOFA[^:]*:\s*)?(.+?)\s*(?:\((?:18|19|20)\d\d\))?\s*/\s*(?:KOFA[^:]*:\s*)?(.+?)\s*(?:\((?:18|19|20)\d\d\))?\s*(?:\([^)]*\))?\s*$", t)
    if m and re.search(r"[A-Za-z]{3}", m.group(2)) and not re.search(r"[A-Za-z]{3}", m.group(1)):
        return yt_clean_title(m.group(2)), re.sub(r"^\[[^\]]*\]\s*", "", m.group(1)).strip()
    return yt_clean_title(t), ""

def yt_clean_title(t):
    x = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", t)
    m = re.match(r"^(.{2,70}?)\s*[-–|]\s*(.+)$", x)
    if m and ("," in m.group(2) or "&" in m.group(2) or re.search(r"movie|film|nollywood|latest|full", m.group(2), re.I)): x = m.group(1)
    x = re.sub(r"\s*\((?:[^)]*\b(movie|film|nollywood|latest)\b[^)]*)\)", "", x, flags=re.I)
    x = re.split(r"\s+[-–|]\s+(?=.*(movie|nollywood|film|latest|nigerian|yoruba|ghana))", x, maxsplit=1, flags=re.I)[0]
    x = re.sub(r"\(?\b(full movie|full film|latest|new|trending|exclusive|hd|4k|nollywood|nigerian|yoruba|ghanaian|african)\b( movies?| films?)?( 20\d\d)?\)?", "", x, flags=re.I)
    x = re.sub(r"\b20\d\d\b", "", x)
    x = re.sub(r"[\[\(]\s*[\]\)]|[|#].*$", "", x)
    x = re.sub(r"\s{2,}", " ", x).strip(" -–|:,.")
    x = re.split(r"\s+(?:starring|ft\.?|feat\.?)\s+|\s+\.\s*|\.(?=[A-Z][a-z])|\s[?]\s", x, flags=re.I)[0].strip()
    if "," in x:  # "TITLE Actor One, Actor Two" -> "TITLE"
        m = re.match(r"^((?:[A-Z0-9'’!?&:.]+\s+)+?)(?=[A-Z][a-z])", x + " ")
        if m: x = m.group(1).strip()
    if x.count("(") < x.count(")"): x = re.sub(r"\)+\s*$", "", x).strip()
    x = re.sub(r"\s*\b(new )?year special( movie)?$|\s*\b(full )?(south )?(hindi )?(dubbed )?movie$|/?8K.*$", "", x, flags=re.I).strip(" -/") or x
    x = (x or t)[:110]
    return re.sub(r"\b(\w)(\w*)", lambda m: m.group(1).upper() + m.group(2).lower(), x) if x.isupper() else x

def yt_run(films, have_ids, per_channel):
    try: chans = json.load(open(P("data", "movie-channels.json"), encoding="utf-8")).get("channels", [])
    except Exception: chans = []
    added = 0
    for ch in chans:
        if ch.get("skip") or time.time() - T0 > BUDGET or (os.environ.get("OLF_NEW_CH") and ch.get("skip_init")): continue
        cid = ch["id"]
        try: ver, name, handle, vids = yt_channel(cid)
        except Exception as e: log("YT channel failed", cid, e); continue
        if not ver and not ch.get("official_note"): log("YT channel not verified, skipped:", ch.get("name"), cid); continue
        n = sum(f.get("channel_id") == cid for f in films) if INIT else 0
        if n >= per_channel: continue
        feed = yt_feed(cid)
        log("YT", name, len(vids), "videos")
        for vid, t, s in vids:
            if n >= per_channel or time.time() - T0 > BUDGET: break
            if "yt:" + vid in have_ids or (s and s < 45 * 60) or YT_BAD.search(t) or BAD.search(t) or not (ch.get("all_long") or YT_FULL.search(t)): continue
            oe = yt_oembed(vid)
            if not oe: continue
            au = (oe.get("author_url") or "").replace("http://", "https://").rstrip("/").lower()
            if handle and au and au != handle.rstrip("/").lower() and cid.lower() not in au: continue
            if not (au and (au == (handle or "").rstrip("/").lower() or cid.lower() in au)): continue  # uploaded by this same official channel
            w = yt_watch(vid) if WATCH_OK[0] else None  # extra check when YouTube lets us read the watch page (it rate-limits cloud IPs)
            if w is None:
                WATCH_OK[0] = False
                if not s: continue
                r = feed.get(vid, {})
                w = {"cid": cid, "secs": s, "desc": r.get("desc", ""), "ok": True, "embed": True, "live": False, "date": r.get("date", ""), "family": True, "views": r.get("views", 0)}
            if w["cid"] != cid or not w["ok"] or not w["embed"] or w["live"] or w["secs"] < 45 * 60 or not w["family"]: continue
            title, orig = yt_split_title(t)
            desc = plain(w["desc"], 600)
            it = {"id": "yt:" + vid, "sec": "yt", "src": "yt", "yt": vid, "lang": ch.get("lang", "English"), "title": title, "orig": orig, "full_title": t[:200], "year": year_of(re.sub(r"\b20(2[5-9])\b", "", t)),
                  "date": w["date"], "dur": w["secs"], "lic": "Official free stream", "channel": name, "channel_id": cid,
                  "channel_url": handle or f"https://www.youtube.com/channel/{cid}", "desc": desc,
                  "genres": [g for g in [ch.get("genre", "Nollywood")] + [g for g in genres_of(t + " " + desc) if g not in ("Drama",)] if g][:4],
                  "thumb": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", "pop": w["views"], "source": f"https://www.youtube.com/watch?v={vid}", "added": TODAY}
            if "Drama" not in it["genres"] and len(it["genres"]) < 2: it["genres"].append("Drama")
            films.append(it); have_ids.add(it["id"]); added += 1; n += 1
            log("  + yt", name, "|", title, w["date"])
        if n: uniq_slugs(films); save({"films": films})  # keep progress if the run is cut short
    return added

def yt_recheck(films):
    """Drop YouTube films that were removed or made non-embeddable (oEmbed stops answering)."""
    keep, dropped = [], 0
    for f in films:
        if f["src"] == "yt" and time.time() - T0 < BUDGET:
            if yt_oembed(f["yt"]) is None:
                time.sleep(1)
                if yt_oembed(f["yt"]) is None: dropped += 1; log("  - yt gone", f["title"]); continue
        keep.append(f)
    return keep, dropped

# ---------------------------------------------------------------- main
def uniq_slugs(films):
    used = set()
    for f in films:
        if f.get("slug") and f["slug"] not in used and not re.match(r"^(\d{4}(-\d+)?|film)$", f["slug"]): used.add(f["slug"]); continue
        t = slugify(f["title"])
        if t == "film" or len(t) < 3: t = slugify(f.get("orig_latin") or "") if f.get("orig_latin") else ("film-" + (f.get("yt") or f["id"].split(":")[-1]).lower())
        base = t + (f"-{f['year']}" if f.get("year") else "")
        s, i = base, 2
        while s in used: s = f"{base}-{i}"; i += 1
        f["slug"] = s; used.add(s)

def main():
    d = load()
    films = d.get("films", [])
    blk_ids, blk_keys = block()
    films = [f for f in films if f.get("ia") not in blk_ids and tkey(f["title"]) not in blk_keys]
    have_ids = {f["id"] for f in films}
    have_keys = {tkey(f["title"]) for f in films if f["sec"] == "free"}
    n_free = sum(f["sec"] == "free" for f in films)
    if not INIT:
        films, dropped = yt_recheck(films)
        log("YouTube recheck dropped", dropped)
    only = os.environ.get("OLF_ONLY", "commons,ia,yt")
    c = a = y = 0
    if "commons" in only: c = commons_run(films, have_ids, have_keys, blk_keys, max(0, 120 - sum(f["src"] == "commons" for f in films)) if INIT else NEW_PER_SOURCE)
    n_free = sum(f["sec"] == "free" for f in films)
    room = max(FREE_TARGET - n_free, 0) if INIT else NEW_PER_SOURCE
    if "ia" in only: a = ia_run(films, have_ids, have_keys, blk_ids, blk_keys, room, max(2, NEW_PER_SOURCE // 4))
    if "yt" in only: y = yt_run(films, have_ids, YT_PER)
    uniq_slugs(films)
    d["films"] = films
    save(d)
    print(f"movies: free={sum(f['sec']=='free' for f in films)} yt={sum(f['sec']=='yt' for f in films)} (+commons {c}, +archive {a}, +youtube {y})")

if __name__ == "__main__":
    main()
