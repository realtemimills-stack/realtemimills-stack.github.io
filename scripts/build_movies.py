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
        act = (f'<a class="btn" id="dl" href="{esc(dl)}" download rel="nofollow noopener">⬇ Download ({esc(size_txt(f.get("size")) or "MP4")})</a>'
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
<div class="mvp"><a href="{esc(f["source"])}" data-embed="{esc(emb)}" data-title="{esc(f["title"])}" data-slug="{f["slug"]}" data-img="{esc(f["thumb"])}" data-free="{1 if free else 0}" rel="noopener" aria-label="Play {esc(f["title"])}"><img src="{f["thumb"]}" alt="{esc(f["title"])} poster" referrerpolicy="no-referrer"><span>▶ Play film</span></a></div>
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
                   ld=[{"@context": "https://schema.org", "@graph": [rec, crumbs]}], extra=MVCSS, js=f'<script src="/js/movie.js?v=2" defer></script>\n' + (f'<script src="/js/movie-subs.js?v={MV}" defer></script>\n' if subs_html else ""))

MXCSS = """<style>
body.mxp{background:#0d0d10}body.mxp .shell,body.mxp main{background:#0d0d10}body.mxp .foot{background:#0d0d10;color:#8a8d91}
.mx{color:#f1f1f1;margin:0 -4px;font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;overflow:hidden}
.mx a{color:inherit;text-decoration:none}.mx h2{font-size:19px;margin:22px 12px 10px;color:#fff;display:flex;justify-content:space-between;align-items:baseline}
.mx h2 a{font-size:14px;color:#a0a3a8;font-weight:500}
.mxs{display:flex;align-items:center;margin:10px 12px;background:#2a2a30;border-radius:12px;padding:0 6px 0 12px;height:46px}
.mxs input{flex:1;min-width:0;background:transparent;border:0;color:#fff;font-size:16px;height:44px;outline:none}.mxs input::placeholder{color:#a0a3a8}
.mxs button{background:none;border:0;color:#f5c542;font-weight:700;font-size:16px;padding:0 8px;cursor:pointer}.mxs svg{width:20px;height:20px;stroke:#d0d0d0;fill:none;stroke-width:2;margin-right:8px;flex:none}
.mxt{display:flex;gap:18px;overflow-x:auto;-webkit-overflow-scrolling:touch;padding:4px 12px 10px;scrollbar-width:none;white-space:nowrap}.mxt::-webkit-scrollbar,.mxr::-webkit-scrollbar,.mxh::-webkit-scrollbar{display:none}
.mxt a{font-size:18px;color:#a0a3a8;flex:none;padding:4px 0}.mxt a.on{color:#fff;font-weight:700}
.mxh{display:flex;align-items:flex-start;overflow-x:auto;overflow-y:hidden;-webkit-overflow-scrolling:touch;scroll-snap-type:x mandatory;scrollbar-width:none}
.mxsl{flex:0 0 100%;scroll-snap-align:start;position:relative}
.mxbg{position:relative;display:block;height:0;padding-top:62%;overflow:hidden;background:#1b1b20}
.mxbg img{position:absolute;top:0;left:0;width:100%;height:100%;object-fit:cover}
.mxbg:after{content:"";position:absolute;left:0;right:0;bottom:0;height:55%;background:linear-gradient(rgba(13,13,16,0),#0d0d10)}
.mxc{position:relative;margin:-46px 12px 0;z-index:2;display:flex;align-items:center;gap:10px;background:#1e1e24;border-radius:12px;padding:8px 10px;box-shadow:0 6px 18px rgba(0,0,0,.45)}
.mxc img{width:54px;height:72px;object-fit:cover;border-radius:6px;flex:none;background:#2a2a30}
.mxc .tx{flex:1;min-width:0}.mxc b{display:block;font-size:17px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.mxc small{color:#a0a3a8;font-size:14px}
.mxd{flex:none;width:40px;height:40px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:#20c980;color:#0d0d10}
.mxd.w{background:#f5c542}.mxd svg{width:20px;height:20px;stroke:#0d0d10;fill:none;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
.mxdots{display:flex;justify-content:center;gap:6px;margin:10px 0 0}.mxdots i{width:6px;height:6px;border-radius:3px;background:#444}.mxdots i.on{width:16px;background:#f5c542}
.mxk{display:flex;gap:6px;overflow-x:auto;padding:0 12px 10px;scrollbar-width:none}.mxk::-webkit-scrollbar{display:none}
.mxk a{flex:none;padding:8px 16px;border-radius:999px;color:#d0d0d0;font-size:15px}.mxk a.on{background:#2a2a30;color:#fff;font-weight:700}
.mxr{display:flex;gap:10px;overflow-x:auto;-webkit-overflow-scrolling:touch;padding:0 12px 4px;scrollbar-width:none}
.mxp2{flex:0 0 31%;max-width:150px;min-width:96px;font-size:13px;line-height:1.3}.mxp2 .ps{position:relative;display:block;padding-top:146%;border-radius:8px;overflow:hidden;background:#1b1b20}
.mxp2 img{position:absolute;top:0;left:0;width:100%;height:100%;object-fit:cover}.mxp2 b{display:block;margin-top:6px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#e8e8e8}
.mxp2 small{color:#8a8d91}.mxp2 .tg{position:absolute;left:5px;top:5px;font-size:10.5px;font-weight:700;padding:2px 6px;border-radius:5px;background:#20c980;color:#0d0d10}.mxp2 .tg.w{background:#f5c542}
.mxn{flex:0 0 42%;max-width:190px;min-width:120px}.mxn .nb{position:absolute;right:6px;bottom:-6px;font:italic 900 64px/1 Georgia,serif;color:rgba(255,255,255,.18);-webkit-text-stroke:2px rgba(255,255,255,.55)}
.mxrk{display:none}.mxrk.on{display:flex}
.mxall{padding:4px 12px 18px}.mxall .mvg a{background:#2a2a30;color:#e8e8e8}.mxall .mvg a.on{background:#f5c542;color:#141414}.mxall .mvlf{background:#2a2a30;color:#fff;border-color:#3a3a42}
.mxall .mvs{grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:10px}.mxall .mv b{color:#e8e8e8;font-weight:500;font-size:13px}.mxall .mv small{color:#8a8d91}
.mxnote{color:#8a8d91;font-size:12.5px;padding:0 12px 16px;line-height:1.5}.mxnote a{color:#f5c542}
@media (max-width:360px){.mxt a{font-size:16px}.mxc b{font-size:15px}.mx h2{font-size:17px}}
</style>
"""
DL_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>'
PLAY_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5l11 7-11 7z"/></svg>'

def tile(f, esc, n=None):
    free = f["sec"] == "free"
    sub = " · ".join(x for x in [str(f.get("year") or ""), (f.get("genres") or [""])[0]] if x)
    nb = f'<span class="nb">{n}</span>' if n else ""
    return (f'<a class="mxp2{" mxn" if n else ""}" href="/movie/{f["slug"]}.html"><span class="ps"><img src="{f["thumb"]}" alt="" loading=lazy decoding="async" referrerpolicy="no-referrer">'
            f'<span class="tg{"" if free else " w"}">{"FREE ⬇" if free else "▶ WATCH"}</span>{nb}</span><b>{esc(f["title"])}</b><small>{esc(sub)}</small></a>')

def movies_page(films, bc):
    esc, SITE = bc.esc, bc.SITE
    free = [f for f in films if f["sec"] == "free"]
    yt = [f for f in films if f["sec"] == "yt"]
    from collections import Counter
    pop = lambda L: sorted(L, key=lambda f: -(f.get("pop") or 0))
    has = lambda f, g: g in (f.get("genres") or [])
    lang = lambda f, l: (f.get("lang") or "") == l
    rows = [  # (id, tab label, row title, films)
        ("trending", "Trending", "Trending now", pop(yt)[:12] + pop(free)[:8]),
        ("nollywood", "Nollywood", "Nollywood: new films", [f for f in pop(yt) if has(f, "Nollywood")][:20]),
        ("yoruba", "Yoruba", "Yoruba films", [f for f in pop(yt) if has(f, "Yoruba")][:20]),
        ("bollywood", "Bollywood", "Bollywood & Indian cinema", [f for f in pop(yt) if has(f, "Bollywood") or has(f, "Indian cinema")][:20]),
        ("korean", "Korean", "Korean classics", [f for f in pop(films) if lang(f, "Korean")][:20]),
        ("download", "Free download", "Free to download & keep", pop(free)[:20]),
        ("african", "African", "African stories", [f for f in pop(films) if has(f, "African") and f["sec"] == "free"][:20]),
        ("music", "Music", "Music films", [f for f in pop(free) if has(f, "Music")][:20]),
        ("black", "Black cinema", "Black cinema classics", [f for f in pop(free) if has(f, "Black cinema")][:20]),
        ("world", "World", "World cinema", [f for f in pop(free) if not lang(f, "English") and not lang(f, "Silent")][:20]),
        ("comedy", "Comedy", "Comedy", [f for f in pop(films) if has(f, "Comedy")][:20]),
        ("scifi", "Sci-Fi & Horror", "Sci-Fi & Horror", [f for f in pop(free) if has(f, "Sci-Fi & Horror")][:20]),
        ("noir", "Crime", "Crime, mystery & noir", [f for f in pop(free) if has(f, "Crime & Mystery") or has(f, "Film Noir")][:20]),
        ("silent", "Silent", "Silent era", [f for f in pop(free) if has(f, "Silent")][:20]),
        ("docs", "Documentary", "Documentaries", [f for f in pop(free) if has(f, "Documentary")][:20]),
    ]
    rows = [r for r in rows if len(r[3]) >= 4]
    tabs = "".join(f'<a href="#row-{r[0]}"{" class=on" if i == 0 else ""}>{esc(r[1])}</a>' for i, r in enumerate(rows))
    hero, seen = [], set()
    for f in pop(yt)[:4] + pop(free)[:3] + [f for f in pop(films) if lang(f, "Korean")][:1]:
        if f["slug"] not in seen: seen.add(f["slug"]); hero.append(f)
    def slide(f):
        free_ = f["sec"] == "free"
        sub = " · ".join(x for x in [str(f.get("year") or ""), (f.get("genres") or [""])[0]] if x)
        act = (f'<a class="mxd" href="/movie/{f["slug"]}.html#dl" aria-label="Download {esc(f["title"])} free">{DL_SVG}</a>' if free_ else
               f'<a class="mxd w" href="/movie/{f["slug"]}.html#play" aria-label="Watch {esc(f["title"])}">{PLAY_SVG}</a>')
        return (f'<div class="mxsl"><a class="mxbg" href="/movie/{f["slug"]}.html" tabindex="-1" aria-hidden="true"><img src="{f["thumb"]}" alt="" decoding="async" referrerpolicy="no-referrer"></a>'
                f'<div class="mxc"><img src="{f["thumb"]}" alt="" loading=lazy referrerpolicy="no-referrer"><a class="tx" href="/movie/{f["slug"]}.html"><b>{esc(f["title"])}</b><small>{esc(sub)}</small></a>{act}</div></div>')
    rk = [("popular", "Popular", pop(films)[:10]), ("top100", "TOP100", pop(films)[:100]),
          ("rk-nolly", "Nollywood", [f for f in pop(yt) if has(f, "Nollywood")][:10]), ("rk-bolly", "Bollywood", [f for f in pop(yt) if has(f, "Bollywood")][:10]),
          ("rk-free", "Free download", pop(free)[:10]), ("rk-korean", "Korean", [f for f in pop(films) if lang(f, "Korean")][:10]),
          ("rk-russian", "Russian", [f for f in pop(free) if lang(f, "Russian")][:10]), ("rk-chinese", "Chinese", [f for f in pop(free) if lang(f, "Chinese")][:10])]
    rk = [r for r in rk if len(r[2]) >= 3]
    rk_chips = "".join(f'<a href="#rk-{r[0]}" data-rk="{r[0]}"{" class=on" if i == 0 else ""}>{esc(r[1])}</a>' for i, r in enumerate(rk))
    rk_rows = "".join(f'<div class="mxr mxrk{" on" if i == 0 else ""}" id="rk-{r[0]}">{"".join(tile(f, esc, n + 1) for n, f in enumerate(r[2]))}</div>' for i, r in enumerate(rk))
    poster_rows = "".join(f'<section id="row-{r[0]}"><h2>{esc(r[2])} <a href="#all" data-g="{r[0]}">All ›</a></h2><div class="mxr">{"".join(tile(f, esc) for f in r[3])}</div></section>' for r in rows)
    lc = Counter(f.get("lang") or "English" for f in films)
    langs = "".join(f'<option value="{gkey(l)}">{esc(l)} ({n})</option>' for l, n in sorted(lc.items(), key=lambda x: (-x[1], x[0])))
    order = ["Nollywood", "Yoruba", "Ghana", "Bollywood", "Indian cinema", "Korean", "African", "Music", "Black cinema", "Comedy", "Drama", "Romance", "Crime & Mystery", "Film Noir",
             "Sci-Fi & Horror", "Western", "Adventure", "Documentary", "Silent", "Family", "Animation"]
    have = {g for f in films for g in f.get("genres", [])}
    gens = [g for g in order if g in have] + sorted(have - set(order))
    chips = '<a href="/movies.html" class="on" data-g="">All</a>' + "".join(f'<a href="/movies.html?g={gkey(g)}" data-g="{gkey(g)}">{esc(g)}</a>' for g in gens)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": SITE + "/movies.html", "url": SITE + "/movies.html", "name": "Olificec Movies: free films to watch and download", "isPartOf": {"@id": SITE + "/#site"}},
        {"@type": "ItemList", "name": "Popular on Olificec Movies", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/movie/{f['slug']}.html", "name": f["title"]} for i, f in enumerate(pop(films)[:30])]}]}
    main = f'''<div class="mx" id="mx">
<form class="mxs" role="search" action="/search.html"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg><label class="sr" for="mq">Search movies</label><input id="mq" name="q" type="search" placeholder="{esc(hero[0]["title"] if hero else "Search movies")}…" autocomplete="off" data-olf-search><button type="submit">Search</button></form>
<nav class="mxt" id="mxt" aria-label="Movie categories">{tabs}</nav>
<div class="mxh" id="mxh" aria-label="Featured films">{"".join(slide(f) for f in hero)}</div>
<div class="mxdots" id="mxdots" aria-hidden="true">{"".join(f"<i{' class=on' if i == 0 else ''}></i>" for i in range(len(hero)))}</div>
<h2>Movie Rankings <a href="#all">All ›</a></h2>
<nav class="mxk" id="mxk" aria-label="Ranking lists">{rk_chips}</nav>
{rk_rows}
{poster_rows}
<section id="all" class="mxall"><h2 style="margin-left:0;margin-right:0">All films <small style="font-size:13px;color:#8a8d91;font-weight:400">{len(films)} · {len(free)} free downloads · {len(yt)} to watch</small></h2>
<div class="mvg" id="mvg" aria-label="Genres">{chips}</div>
<label class="sr" for="mvl">Language</label><select id="mvl" class="mvlf"><option value="">All languages ({len(films)})</option>{langs}</select>
<p class="mut small" id="mvcount" aria-live="polite"></p>
<div class="mvs" id="free">{"".join(card(f, esc) for f in pop(yt) + pop(free))}</div></section>
<p class="mxnote">Only free and legal films: <b style="color:#20c980">FREE ⬇</b> films are public domain or Creative Commons (licence checked on archive.org / Wikimedia Commons) and you can download them; <b style="color:#f5c542">▶ WATCH</b> films stream from the studios' own official YouTube channels, watch only. <a href="/dmca.html">Copyright &amp; takedown</a></p>
</div>'''
    return bc.page("Movies: watch free films online & download | Olificec", f"Watch {len(films)} free movies on Olificec: Nollywood, Yoruba, Bollywood and Korean films from official channels, plus {len(free)} public-domain and Creative Commons films you can download, in {len(lc)} languages.",
                   "/movies.html", "/movies.html", main, bc.CSP, ld=[ld], extra=MVCSS + MXCSS, js=f'<script src="/js/movies.js?v=2" defer></script>\n', bodycls="mxp")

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
