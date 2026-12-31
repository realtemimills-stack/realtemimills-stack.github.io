#!/usr/bin/env python3
"""Olificec Domains registry: builds data/domains.json (free artist addresses under olificec.dpdns.org).

Sources, highest priority first:
  1. RESERVED names below (system names and Olificec's own).
  2. "manual" entries already in data/domains.json (hand-added by Temi/Hark; kept as they are).
  3. Approved claims: Firestore "songs" documents with status == "domain" (written by the Approve
     button for domain claims in admin.html). Fields: domain, artist, link (target).
  4. Every artist profile in data/artists.json -> /artist/<slug>.html.
Free, runs on GitHub Actions every 30 minutes. No secrets: the public web key only reads public data.
"""
import json, os, re, sys, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
SITE = "https://olificec.dpdns.org"
PROJECT = "olificec-community"
API_KEY = "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo"  # public web key (same one the site uses)
FS = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents"
NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,28})[a-z0-9]$")

RESERVED = {
    "www": SITE + "/", "ai": "https://ai.olificec.dpdns.org/", "api": "", "mail": "", "admin": "", "temimills": "/artist/temi-mills.html",
    "olificec": "/", "domains": "/domains.html", "blog": "https://www.olificec.dpdns.org/", "app": "", "dns": "", "ns1": "", "ns2": "",
    "ftp": "", "smtp": "", "imap": "", "pop": "", "webmail": "", "cpanel": "", "dashboard": "", "root": "", "support": "", "help": "",
    "status": "", "static": "", "cdn": "", "dev": "", "test": "", "login": "", "account": "", "secure": "", "billing": "", "pay": "",
}

def fs_val(v):
    for k in ("stringValue", "booleanValue", "integerValue", "doubleValue", "timestampValue"):
        if k in v: return v[k]
    return None

def approved_claims():
    out, tok = [], ""
    for _ in range(20):
        u = f"{FS}/songs?pageSize=300&key={API_KEY}" + (f"&pageToken={tok}" if tok else "")
        req = urllib.request.Request(u, headers={"User-Agent": "OlificecBot/1.0", "Referer": SITE + "/"})
        d = json.loads(urllib.request.urlopen(req, timeout=25).read())
        for doc in d.get("documents", []):
            x = {k: fs_val(v) for k, v in doc.get("fields", {}).items()}
            if x.get("status") == "domain": out.append(x)
        tok = d.get("nextPageToken")
        if not tok: break
    return out

def safe_target(t):
    t = str(t or "").strip()
    if t.startswith("/") and not t.startswith("//"): return t[:300]
    if re.match(r"^https://[^\s\"'<>]+$", t): return t[:300]
    return ""

def main():
    fp = P("data", "domains.json")
    try: old = json.load(open(fp, encoding="utf-8"))
    except Exception: old = {}
    olddom = old.get("domains", {})
    dom = {}
    for k, v in olddom.items():
        if v.get("type") == "manual" and k not in RESERVED: dom[k] = v
    try:
        claims = approved_claims(); fs_ok = True
    except Exception as e:
        print("Firestore not readable, keeping previous claims:", e, file=sys.stderr); fs_ok = False
        claims = [{"domain": k, "artist": v.get("artist", ""), "link": v.get("to", "")} for k, v in olddom.items() if v.get("type") == "claim"]
    for c in claims:
        n = str(c.get("domain") or "").lower().strip()
        if n in RESERVED or n in dom or not NAME_RE.match(n): continue
        to = safe_target(c.get("link")) or "/domains.html?q=" + n
        dom[n] = {"to": to, "artist": str(c.get("artist") or "")[:80], "type": "claim"}
    try: artists = json.load(open(P("data", "artists.json"), encoding="utf-8")).get("artists", [])
    except Exception: artists = []
    for a in artists:
        s = a.get("slug", "")
        if s and s not in RESERVED and s not in dom and re.match(r"^[a-z0-9-]+$", s) and os.path.exists(P("artist", s + ".html")):
            dom[s] = {"to": f"/artist/{s}.html", "artist": a.get("name", ""), "type": "artist"}
    reserved = sorted(RESERVED)
    redirects = {k: v for k, v in RESERVED.items() if v}
    body = {"_note": "Olificec Domains: free artist addresses <name>.olificec.dpdns.org (and olificec.dpdns.org/@name). Built by scripts/sync_domains.py. "
                     "Add a hand-made entry with type \"manual\"; it is kept as is.",
            "zone": "olificec.dpdns.org", "subdomains_live": bool(old.get("subdomains_live", False)), "reserved": reserved, "reserved_redirects": redirects,
            "domains": dict(sorted(dom.items()))}
    same = {k: v for k, v in old.items() if k != "updated"} == body
    if same:
        print("domains.json unchanged,", len(dom), "names"); return
    body["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    open(fp, "w", encoding="utf-8").write(json.dumps(body, ensure_ascii=False, indent=1) + "\n")
    print("domains.json written,", len(dom), "names, firestore", "ok" if fs_ok else "unreachable")

if __name__ == "__main__":
    main()
