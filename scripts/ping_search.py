#!/usr/bin/env python3
"""Tell Bing, Yandex, Seznam, Naver (IndexNow) about new/changed song, artist and video pages. Free.
Google retired sitemap pings in 2023; it reads sitemap.xml (listed in robots.txt and Search Console) on its own."""
import json, os, subprocess, sys, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = "olificec.dpdns.org"; KEY = "8c7c6d20d9b74c4a9e3a7fac6dcdf103"
def changed():
    try:
        out = subprocess.run(["git", "status", "--porcelain", "--", "song", "artist", "video", "artists.html", "videos.html"], cwd=ROOT, capture_output=True, text=True).stdout
    except Exception:
        out = ""
    urls = []
    for line in out.splitlines():  # only brand-new pages, so the 30-minute rebuilds do not spam search engines
        if not line.startswith("??"): continue
        p = line[3:].strip(); fp = os.path.join(ROOT, p)
        files = [os.path.join(p, f) for f in sorted(os.listdir(fp))] if os.path.isdir(fp) else [p]
        urls += [f"https://{HOST}/{f.rstrip('/')}" for f in files if f.endswith(".html")]
    return urls
urls = sys.argv[1:] or changed()
if not urls: print("nothing to ping"); sys.exit(0)
urls = urls[:10000] + [f"https://{HOST}/sitemap.xml"]
body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"https://{HOST}/{KEY}.txt", "urlList": urls}).encode()
req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, headers={"Content-Type": "application/json; charset=utf-8"})
try:
    with urllib.request.urlopen(req, timeout=30) as r: print("IndexNow", r.status, len(urls), "urls")
except Exception as e:
    print("IndexNow failed:", e)
