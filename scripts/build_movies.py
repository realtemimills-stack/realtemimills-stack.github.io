#!/usr/bin/env python3
"""Olificec Movies pages: /movies.html and one page per film at /movie/<slug>.html, from data/movies.json
(written by scripts/find_movies.py). Called by build_catalog.py, so pages share the site chrome, the back bar
and the nav. Nothing here copies video: players are archive.org / Wikimedia Commons / YouTube embeds, and the
Download button (free-licence films only) points at the file on archive.org or upload.wikimedia.org.
Pages work without JavaScript: the poster is a plain link to the film on its source site; /js/movie.js (ES5)
swaps it for the embedded player on tap, and /js/movies.js adds the genre filter.
"""
import json, os, re, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
MV = "1"

def load():
    try: films = json.load(open(P("data", "movies.json"), encoding="utf-8")).get("films", [])
    except Exception: films = []
    try: fix = json.load(open(P("data", "movie-titles.json"), encoding="utf-8")).get("titles", {})
    except Exception: fix = {}
    for f in films:
        if f.get("id") in fix: f["title"] = fix[f["id"]]
    return [f for f in films if f.get("slug") and f.get("title")]

def gkey(g): return re.sub(r"[^a-z0-9]+", "-", g.lower()).strip("-")

def mins(s):
    s = int(s or 0)
    if not s: return ""
    h, m = divmod(round(s / 60), 60)
    return f"{h} h {m} min" if h else f"{m} min"

def iso_dur(s):
    s = int(s or 0); h, r = divmod(s, 3600); m = r // 60
    return f"PT{h}H{m}M" if s else None

def size_txt(b):
    b = int(b or 0)
    if not b: return ""
    return f"{b / 1e9:.1f} GB" if b >= 1e9 else f"{round(b / 1e6)} MB"

def embed_of(f):
    if f["src"] == "ia": return "https://archive.org/embed/" + f["ia"]
    if f["src"] == "commons": return "https://commons.wikimedia.org/wiki/File:" + f["commons"].replace(" ", "_") + "?embedplayer=yes"
    return f"https://www.youtube-nocookie.com/embed/{f['yt']}?autoplay=1&rel=0"

def download_of(f):
    if f["sec"] != "free": return ""
    if f["src"] == "ia": return "https://archive.org/download/" + f["ia"] + "/" + "/".join(urllib.parse.quote(x) for x in f["file"].split("/"))
    return f.get("file_url") or ""

MVCSS = """<style>
.mvh p{margin:4px 0 8px}.mvs{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:12px}
.mv{display:block;color:inherit;text-decoration:none;font-size:13px;line-height:1.3}.mv .po{position:relative;display:block;padding-top:145%;border-radius:10px;overflow:hidden;background:#1b1b20}
.mv .po.w{padding-top:56.25%}.mv img{position:absolute;top:0;left:0;width:100%;height:100%;object-fit:cover}.mv b{display:block;margin-top:6px;font-size:14px}
.mv small{color:#8a8d91}.mv .bd{position:absolute;left:6px;bottom:6px;background:rgba(0,0,0,.78);color:#f5c542;font-size:11px;font-weight:700;padding:3px 7px;border-radius:6px}
.mvg{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}.mvg a{display:inline-block;padding:6px 12px;border-radius:999px;background:#f0f2f5;color:#1c1e21;font-size:13px;font-weight:600;text-decoration:none}
.mvg a.on{background:#d71920;color:#fff}body.dk .mvg a{background:#26262d;color:#f1f1f1}body.dk .mvg a.on{background:#f5c542;color:#141414}
.mvp{position:relative;padding-top:56.25%;background:#000;border-radius:12px;overflow:hidden;margin:0 0 10px}.mvp iframe,.mvp a{position:absolute;top:0;left:0;width:100%;height:100%;border:0}
.mvp a img{width:100%;height:100%;object-fit:contain;opacity:.75}.mvp a span{position:absolute;left:50%;top:50%;-webkit-transform:translate(-50%,-50%);transform:translate(-50%,-50%);background:#d71920;color:#fff;font-weight:800;font-size:18px;padding:14px 22px;border-radius:999px;white-space:nowrap}
.mvm{display:flex;flex-wrap:wrap;gap:6px 14px;color:#65676b;font-size:14px;margin:4px 0 10px}.mvl{display:inline-block;background:#e8f5e9;color:#1b5e20;font-weight:700;font-size:12px;padding:3px 8px;border-radius:6px}
.mvl.y{background:#fff4d6;color:#7a5200}.mvsv{position:relative;background:#000;border-radius:12px;overflow:hidden}.mvsv video{display:block;width:100%;max-height:70vh;background:#000}
.mvcap{position:absolute;left:0;right:0;bottom:54px;text-align:center;pointer-events:none;padding:0 8px}.mvcap span{display:inline-block;background:rgba(0,0,0,.78);color:#fff;font-size:17px;line-height:1.35;padding:4px 10px;border-radius:6px;white-space:pre-line}
.mvsr{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.mvsr select,.mvlf{height:36px;border-radius:8px;border:1px solid #ccd0d5;padding:0 8px;font-size:14px;background:#fff;color:#1c1e21}
.mvf{font-size:14px;margin:6px 0}.mvf b{color:#65676b;font-weight:600}.mvd{font-size:15px;line-height:1.55}.mvn{font-size:12.5px;color:#8a8d91;margin-top:8px}.mvc{display:inline-block;margin:0 0 6px}
</style>
"""

def poster(f, lazy=True):
    wide = f["src"] == "yt"
    return (f'<span class="po{" w" if wide else ""}"><img src="{f["thumb"]}" alt="" width="{320 if wide else 180}" height="{180 if wide else 260}"'
            f'{" loading=lazy" if lazy else ""} decoding="async" referrerpolicy="no-referrer"><span class="bd">{"⬇ Free download" if f["sec"] == "free" else "▶ Watch free"}</span></span>')

def card(f, esc):
    g = " ".join(gkey(x) for x in f.get("genres", []))
    lg = gkey(f.get("lang") or "English")
    sub = " · ".join(x for x in [str(f.get("year") or ""), (f.get("genres") or [""])[0], f.get("lang") if f.get("lang") not in (None, "", "English") else ""] if x)
    return f'<a class="mv" href="/movie/{f["slug"]}.html" data-g="{esc(g)}" data-l="{esc(lg)}">{poster(f)}<b>{esc(f["title"])}</b><small>{esc(sub)}</small></a>'

def might_like(cur, films, n=8):
    mine = set(cur.get("genres", []))
    def sc(x):
        return (len(mine & set(x.get("genres", []))) * 2 + (x["sec"] == cur["sec"]) + ((x.get("genres") or [""])[0] == (cur.get("genres") or [""])[0]), x.get("pop") or 0)
    pool = [x for x in films if x["slug"] != cur["slug"]]
    return sorted(pool, key=sc, reverse=True)[:n]

def movie_page(f, films, bc):
    esc, SITE = bc.esc, bc.SITE
    free = f["sec"] == "free"
    emb, dl = embed_of(f), download_of(f)
    src_name = {"ia": "Internet Archive", "commons": "Wikimedia Commons", "yt": f.get("channel", "YouTube")}[f["src"]]
    meta = [x for x in [str(f.get("year") or ""), mins(f.get("dur")), " · ".join(f.get("genres", [])[:3])] if x]
    lic = (f'<span class="mvl">{esc(f["lic"])}</span>' if free else '<span class="mvl y">Official free stream</span>')
    desc = f.get("desc") or (f"{f['title']} is a full-length film{' from ' + str(f['year']) if f.get('year') else ''}, free to watch on Olificec Movies.")
    if free:
        act = (f'<a class="btn" href="{esc(dl)}" download rel="nofollow noopener">⬇ Download ({esc(size_txt(f.get("size")) or "MP4")})</a>'
               f'<a class="btn g" href="{esc(f["source"])}" rel="noopener" target="_blank">Open on {esc(src_name)}</a>')
        note = (f'Free to watch, download and share: this film is {"in the public domain" if "public domain" in f["lic"].lower() else "under a " + esc(f["lic"]) + " licence"}'
                f' (<a href="{esc(f.get("lic_url") or f["source"])}" rel="noopener nofollow" target="_blank">licence details</a>), as stated by its source, {esc(src_name)}. '
                f'The file downloads straight from {esc(src_name)}; Olificec does not host it.')
    else:
        act = (f'<a class="btn g" href="{esc(f["source"])}" rel="noopener" target="_blank">Watch on YouTube</a>'
               f'<a class="btn g" href="{esc(f["channel_url"])}" rel="noopener" target="_blank">{esc(f["channel"])} channel</a>')
        note = (f'Streams free from the official verified YouTube channel of <b>{esc(f["channel"])}</b>. Watch only: YouTube\'s terms do not allow downloads, '
                f'so there is no download button. If the channel removes the film, it leaves Olificec too.')
    facts = "".join(f'<p class="mvf"><b>{k}:</b> {esc(v)}</p>' for k, v in (("Original title", f.get("orig")), ("Language", f.get("lang")), ("Director", f.get("director")), ("Cast", ", ".join(f.get("cast") or []))) if v)
    if f.get("wd"): facts += f'<p class="mvf"><b>Film facts:</b> <a href="https://www.wikidata.org/wiki/{esc(f["wd"])}" rel="noopener nofollow" target="_blank">Wikidata</a></p>'
    subs_html = ""
    if free and f["src"] == "ia" and f.get("subs"):
        base = "https://archive.org/download/" + f["ia"] + "/"
        sl = [{"u": base + "/".join(urllib.parse.quote(x) for x in sb["name"].split("/")), "l": (sb.get("lang") or "original").upper() if len(sb.get("lang") or "") <= 3 else sb["lang"]} for sb in f["subs"]]
        ll = {"English": "en", "French": "fr", "German": "de", "Spanish": "es", "Italian": "it", "Russian": "ru", "Chinese": "zh-CN", "Swedish": "sv", "Portuguese": "pt", "Japanese": "ja"}
        subs_html = (f'<section id="mvsub" class="mvsb" data-id="{esc(f["slug"])}" data-video="{esc(dl)}" data-lang="en" data-subs="{esc(json.dumps(sl))}">'
                     f'<h2 style="font-size:17px;margin:12px 0 6px">Subtitles</h2><p class="mvn" style="margin:0 0 6px">Subtitle files from the film\'s archive.org page. The player can translate them into your language.</p>'
                     f'<ul>{"".join(f"<li><a href={chr(34)}{esc(x[chr(117)])}{chr(34)} rel={chr(34)}nofollow{chr(34)}>{esc(x[chr(108)])} subtitles</a></li>" for x in sl)}</ul></section>')
    ml = might_like(f, films)
    rec = {"@type": "Movie", "@id": f"{SITE}/movie/{f['slug']}.html#movie", "name": f["title"], "url": f"{SITE}/movie/{f['slug']}.html",
           "image": f["thumb"], "description": desc[:300], "genre": f.get("genres", [])}
    if f.get("year"): rec["dateCreated"] = str(f["year"])
    if f.get("lang"): rec["inLanguage"] = f["lang"]
    if f.get("cast"): rec["actor"] = [{"@type": "Person", "name": c} for c in f["cast"]]
    if f.get("director"): rec["director"] = {"@type": "Person", "name": f["director"]}
    if iso_dur(f.get("dur")): rec["duration"] = iso_dur(f["dur"])
    if free and f.get("lic_url"): rec["license"] = f["lic_url"]
    if free: rec["isAccessibleForFree"] = True
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
              {"@type": "ListItem", "position": 2, "name": "Movies", "item": SITE + "/movies.html"}, {"@type": "ListItem", "position": 3, "name": f["title"]}]}
    main = f'''<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/movies.html">Movies</a> › <span>{esc(f["title"])}</span></nav>
<section class="card pad" id="play"><h1>{esc(f["title"])}</h1>
<div class="mvm">{"".join(f"<span>{esc(x)}</span>" for x in meta)}{lic}</div>
<div class="mvp"><a href="{esc(f["source"])}" data-embed="{esc(emb)}" data-title="{esc(f["title"])}" rel="noopener" aria-label="Play {esc(f["title"])}"><img src="{f["thumb"]}" alt="{esc(f["title"])} poster" referrerpolicy="no-referrer"><span>▶ Play film</span></a></div>
<p>{act}</p>
{facts}
<p class="mvd">{esc(desc)}</p>
{subs_html}
<p class="mvn">{note} Something wrong? <a href="/dmca.html">Copyright &amp; takedown</a>.</p>
</section>
<section class="card pad"><h2>You might like</h2><div class="mvs">{"".join(card(x, esc) for x in ml)}</div>
<p><a class="btn g" href="/movies.html">All movies</a></p></section>'''
    return bc.page(f"{f['title']}{' (' + str(f['year']) + ')' if f.get('year') else ''}: watch{' & download' if free else ''} free | Olificec Movies",
                   (f"Watch {f['title']} free online" + (" and download it to watch offline" if free else f" from the official {f.get('channel', '')} channel") + f". {desc}")[:300],
                   f"/movie/{f['slug']}.html", "/movies.html", main, bc.CSP, og=f["thumb"] if f["thumb"].startswith("https://i.ytimg.com") else None,
                   ld=[{"@context": "https://schema.org", "@graph": [rec, crumbs]}], extra=MVCSS, js=f'<script src="/js/movie.js?v={MV}" defer></script>\n' + (f'<script src="/js/movie-subs.js?v={MV}" defer></script>\n' if subs_html else ""))

def movies_page(films, bc):
    esc, SITE = bc.esc, bc.SITE
    free = [f for f in films if f["sec"] == "free"]
    yt = [f for f in films if f["sec"] == "yt"]
    order = ["Nollywood", "Yoruba", "Ghana", "African", "Music", "Black cinema", "Comedy", "Drama", "Romance", "Crime & Mystery", "Film Noir",
             "Sci-Fi & Horror", "Western", "Adventure", "Documentary", "Silent", "Family", "Animation"]
    have = {g for f in films for g in f.get("genres", [])}
    gens = [g for g in order if g in have] + sorted(have - set(order))
    from collections import Counter
    lc = Counter(f.get("lang") or "English" for f in films)
    langs = "".join(f'<option value="{gkey(l)}">{esc(l)} ({n})</option>' for l, n in sorted(lc.items(), key=lambda x: (-x[1], x[0])))
    chips = '<a href="/movies.html" class="on" data-g="">All</a>' + "".join(f'<a href="/movies.html?g={gkey(g)}" data-g="{gkey(g)}">{esc(g)}</a>' for g in gens)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": SITE + "/movies.html", "url": SITE + "/movies.html", "name": "Olificec Movies: free films to watch and download",
         "isPartOf": {"@id": SITE + "/#site"}},
        {"@type": "ItemList", "name": "Free films on Olificec", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/movie/{f['slug']}.html", "name": f["title"]} for i, f in enumerate(films[:30])]}]}
    main = f'''<section class="card pad mvh"><h1>Olificec Movies</h1>
<p class="mut">Free films for everyone, everywhere. <b>{len(free)}</b> films you can watch and download to keep (public domain and Creative Commons) and <b>{len(yt)}</b> films streaming free from the studios' own official YouTube channels: Nollywood, Yoruba, Ghana, Bollywood, Tamil, Korean classics and more, in {len(lc)} languages.</p>
<form class="srch" role="search" action="/search.html"><label class="sr" for="mq">Search movies</label><input id="mq" name="q" type="search" placeholder="Search movies, songs, artists" autocomplete="off"></form>
<div class="mvg" id="mvg" aria-label="Genres">{chips}</div>
<label class="sr" for="mvl">Language</label><select id="mvl" class="mvlf"><option value="">All languages ({len(films)})</option>{langs}</select>
<p class="mut small" id="mvcount" aria-live="polite"></p></section>
<section class="card pad" id="youtube"><h2>▶ Watch online: from official studio channels <small class="mut">({len(yt)})</small></h2>
<p class="mut small" style="margin:0 0 10px">Full films posted free by verified official studio and distributor channels. Watch only; downloads aren't allowed for these.</p>
<div class="mvs">{"".join(card(f, esc) for f in yt)}</div></section>
<section class="card pad" id="free"><h2>⬇ Watch + Download: free-licence films <small class="mut">({len(free)})</small></h2>
<p class="mut small" style="margin:0 0 10px">Public-domain and Creative Commons films from the Internet Archive and Wikimedia Commons: classics, music films, Black cinema and African stories. Download and keep them for offline watching.</p>
<div class="mvs">{"".join(card(f, esc) for f in free)}</div></section>
<section class="card pad"><p class="mut small" style="margin:0">Olificec only lists films that are free and legal to show: the licence of every download is checked on its source, and streaming films come only from the rights holders' own channels. <a href="/dmca.html">Copyright &amp; takedown</a></p></section>'''
    return bc.page("Movies: watch free films online & download | Olificec", f"Watch {len(films)} free movies on Olificec: new Nollywood, Yoruba and Ghana films from official channels, plus {len(free)} public-domain and Creative Commons classics, music films and African stories you can download.",
                   "/movies.html", "/movies.html", main, bc.CSP, ld=[ld], extra=MVCSS, js=f'<script src="/js/movies.js?v={MV}" defer></script>\n')

def build(bc):
    films = load()
    if not films: return []
    os.makedirs(P("movie"), exist_ok=True)
    keep = set()
    for f in films:
        name = f["slug"] + ".html"; keep.add(name)
        h = movie_page(f, films, bc); fp = P("movie", name)
        if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != h: open(fp, "w", encoding="utf-8").write(h)
    for n in os.listdir(P("movie")):
        if n.endswith(".html") and n not in keep: os.remove(P("movie", n))
    h = movies_page(films, bc)
    if not os.path.exists(P("movies.html")) or open(P("movies.html"), encoding="utf-8").read() != h: open(P("movies.html"), "w", encoding="utf-8").write(h)
    return films

def search_rows(films, skey, sphon):
    """Rows for data/search-index.json 'm': [slug, title, year, key, section f|y, first genre]."""
    return [[f["slug"], f["title"], f.get("year") or "", skey(f["title"]), "f" if f["sec"] == "free" else "y", (f.get("genres") or [""])[0], f.get("lang") or ""] for f in films]
