#!/usr/bin/env python3
"""Olificec back bar + gold loading line.

apply(html, home=False) adds /olf-bar.css + /js/olf-bar.js and, right after <body>, the loading line and
(except on the home page) a sticky "Back" bar. Idempotent. build_catalog.py runs it on every page it builds and,
via stamp_static(), on hand-made pages too (incl. new /p/ pages), so the bar survives every rebuild.
"""
import os, re

V = "1"
HEAD = f'<link rel="stylesheet" href="/olf-bar.css?v={V}">\n<script src="/js/olf-bar.js?v={V}" defer></script>\n'
LINE = '<div class="olf-ld" id="olf-ld" aria-hidden="true"></div>\n'
BAR = '<nav class="olf-bb{fx}" aria-label="Back"><a class="olf-bk" href="/" data-olf-back>&larr; Back</a><a class="olf-hm" href="/">Olificec</a></nav>\n'
FXPAD = '<style>body{padding-top:68px!important}</style>\n'
SKIP_DIRS = ("ads/", "go/", ".git/", ".github/", "node_modules/", "song/", "artist/", "video/", "media/", "data/")  # song/artist/video are stamped by page()
SKIP_FILES = {"embed.html", "widget.html"}  # shown inside other sites' iframes

def apply(h, home=False):
    if 'id="olf-ld"' in h: return h
    m = re.search(r"<body[^>]*>", h, re.I)
    if not m or "</head>" not in h.lower(): return h
    flex = bool(re.search(r"body\s*\{[^}]*display\s*:\s*(?:-webkit-)?(?:flex|grid)", h))
    ins = LINE + ("" if home else BAR.format(fx=" fx" if flex else "") + (FXPAD if flex else ""))
    h = h[:m.end()] + "\n" + ins + h[m.end():].lstrip("\n")
    i = h.lower().index("</head>")
    return h[:i] + HEAD + h[i:]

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
