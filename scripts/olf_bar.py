#!/usr/bin/env python3
"""Olificec back bar + gold loading line.

apply(html, home=False) adds /olf-bar.css + /js/olf-bar.js and, right after <body>, the loading line and
(except on the home page) a sticky "Back" bar. Idempotent. build_catalog.py runs it on every page it builds and,
via stamp_static(), on hand-made pages too (incl. new /p/ pages), so the bar survives every rebuild.
"""
import os, re

V = "2"
EXTRA = '<script src="/js/olf-extra.js?v=1" defer></script>\n'  # language picker (whole-site translator) + Install app button
HEAD = f'<link rel="stylesheet" href="/olf-bar.css?v={V}">\n<script src="/js/olf-bar.js?v={V}" defer></script>\n' + EXTRA
# Sources the translator, subtitle translation, lyrics helper and archive.org subtitles need, added to each page's own CSP.
CSP_MORE = {"script-src": ["https://translate.google.com", "https://translate.googleapis.com", "https://translate-pa.googleapis.com"],
            "style-src": ["https://www.gstatic.com", "https://translate.googleapis.com"],
            "connect-src": ["https://translate.googleapis.com", "https://translate-pa.googleapis.com", "https://api.mymemory.translated.net", "https://api.datamuse.com", "https://archive.org", "https://*.archive.org"],
            "frame-src": ["https://translate.googleapis.com", "https://archive.org", "https://commons.wikimedia.org"],
            "media-src": ["https://archive.org", "https://*.archive.org"]}

def csp_more(h):
    m = re.search(r'(<meta http-equiv="Content-Security-Policy" content=")([^"]+)(")', h)
    if not m: return h
    pol = m.group(2)
    for k, srcs in CSP_MORE.items():
        mm = re.search(r"(^|;\s*)" + re.escape(k) + r" ([^;]*)", pol)
        if not mm: continue
        cur = mm.group(2).split()
        if "https:" in cur and k in ("media-src", "img-src"): continue
        add = [x for x in srcs if x not in cur]
        if add: pol = pol[:mm.end(2)] + " " + " ".join(add) + pol[mm.end(2):]
    return h[:m.start(2)] + pol + h[m.end(2):]

LINE = '<div class="olf-ld" id="olf-ld" aria-hidden="true"></div>\n'
MV = '<a class="olf-mv" href="/movies.html">Movies</a>'
BAR = '<nav class="olf-bb{fx}" aria-label="Back"><a class="olf-bk" href="/" data-olf-back>&larr; Back</a>' + MV + '<a class="olf-hm" href="/">Olificec</a></nav>\n'
FXPAD = '<style>body{padding-top:68px!important}</style>\n'
SKIP_DIRS = ("ads/", "go/", ".git/", ".github/", "node_modules/", "song/", "artist/", "video/", "movie/", "media/", "data/")  # song/artist/video are stamped by page()
SKIP_FILES = {"embed.html", "widget.html"}  # shown inside other sites' iframes

TAB_MOVIES = ('<a href="/movies.html"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 11h16v8a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/>'
              '<path d="M4 11 3.4 7.6a1 1 0 0 1 .8-1.2l13.8-2.4a1 1 0 0 1 1.2.8L19.7 7 4 11"/><path d="m8.2 5.6 2.6 3.6M13.2 4.7l2.6 3.6"/></svg><span>Movies</span></a>')

def add_tab(h):
    """Bottom tab bar (mobile): Home · Artists · Music · Movies · News · Fans. Movies goes after Music; active on /movies.html and /movie/*."""
    i = h.find('<nav class="tabs"')
    if i < 0: return h
    j = h.find("</nav>", i)
    blk = h[i:j]
    if "/movies.html" in blk: return h
    k = blk.find('<a href="/music-hub.html"')
    k = blk.find("</a>", k) + 4 if k >= 0 else len(blk)
    tab = TAB_MOVIES
    if re.search(r'<link rel="canonical" href="[^"]*/movies?(\.html|/)', h) and ' class=on' not in blk and 'class="on"' not in blk:
        tab = tab.replace('<a href="/movies.html">', '<a href="/movies.html" class=on>', 1)
    return h[:i] + blk[:k] + tab + blk[k:] + h[j:]

def upgrade(h):
    """Pages stamped before the Movies link: add it to the existing back bar (and load the newer bar CSS)."""
    if 'class="olf-bb' in h and 'class="olf-mv"' not in h:
        h = h.replace('data-olf-back>&larr; Back</a><a class="olf-hm"', 'data-olf-back>&larr; Back</a>' + MV + '<a class="olf-hm"', 1)
    h = h.replace("/olf-bar.css?v=1", "/olf-bar.css?v=" + V).replace("/js/olf-bar.js?v=1", "/js/olf-bar.js?v=" + V)
    if "/js/olf-extra.js" not in h and "</head>" in h: h = h.replace("</head>", EXTRA + "</head>", 1)
    return add_tab(csp_more(h))

def apply(h, home=False):
    if 'id="olf-ld"' in h: return upgrade(h)
    m = re.search(r"<body[^>]*>", h, re.I)
    if not m or "</head>" not in h.lower(): return h
    flex = bool(re.search(r"body\s*\{[^}]*display\s*:\s*(?:-webkit-)?(?:flex|grid)", h))
    ins = LINE + ("" if home else BAR.format(fx=" fx" if flex else "") + (FXPAD if flex else ""))
    h = h[:m.end()] + "\n" + ins + h[m.end():].lstrip("\n")
    i = h.lower().index("</head>")
    return add_tab(csp_more(h[:i] + HEAD + h[i:]))

def stamp_static(root):
    changed = []
    for dp, dn, fn in os.walk(root):
        rel_d = os.path.relpath(dp, root).replace(os.sep, "/") + "/"
        if rel_d == "./": rel_d = ""
        if any(rel_d.startswith(s) for s in SKIP_DIRS): dn[:] = []; continue
        for f in fn:
            if not f.endswith(".html") or (not rel_d and f in SKIP_FILES): continue
            p = os.path.join(dp, f)
            h = open(p, encoding="utf-8").read()
            if "http-equiv=\"refresh\"" in h and "location.replace" in h: continue  # redirect stubs
            h2 = apply(h, home=(rel_d == "" and f == "index.html"))
            if h2 != h:
                open(p, "w", encoding="utf-8").write(h2); changed.append(rel_d + f)
    return changed

if __name__ == "__main__":
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    c = stamp_static(root)
    if "--generated" in sys.argv:
        for d in ("song", "artist", "video"):
            for f in os.listdir(os.path.join(root, d)):
                if f.endswith(".html"):
                    p = os.path.join(root, d, f); h = open(p, encoding="utf-8").read(); h2 = apply(h)
                    if h2 != h: open(p, "w", encoding="utf-8").write(h2); c.append(d + "/" + f)
    print("stamped", len(c))
