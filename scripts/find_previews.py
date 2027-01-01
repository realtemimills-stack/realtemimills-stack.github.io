#!/usr/bin/env python3
"""Olificec: make every song playable. For each song without an official Audiomack/SoundCloud player, look up, in order:
  1. Audius full track   - only when the Audius account is VERIFIED, its name equals the artist exactly and the title matches exactly
  2. Deezer 30 s preview - exact artist + title match on the keyless api.deezer.com search; only the track id + link are stored
                           (preview URLs are signed and expire, so the page asks Deezer for a fresh one when someone presses play)
  3. iTunes 30 s preview - exact artist + title match on the iTunes Search API; shown with Apple's "Listen on Apple Music" badge
Writes data/audio-previews.json (slug -> source). Stores ids and links only: no audio is ever downloaded or committed.
Rate limits: Audius ~5/s, Deezer < 50 per 5 s, iTunes ~20 per minute. Deezer refuses datacentre IPs (GitHub runners, proxies):
when it answers "Access Denied" the Deezer step is switched off for the run and iTunes is used.
"""
import json, os, re, sys, time, unicodedata, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
UA = {"User-Agent": "OlificecCatalog/1.0 (https://olificec.dpdns.org; ogmakeway@gmail.com)"}
BUDGET = float(os.environ.get("OLF_PV_BUDGET", "1500"))   # seconds per run
MAX = int(os.environ.get("OLF_PV_MAX", "5000"))
RETRY_DAYS = int(os.environ.get("OLF_PV_RETRY_DAYS", "30"))
ITUNES_GAP = 3.1   # ~19 per minute
DEEZER_GAP = 0.12  # < 50 per 5 s
log = lambda *a: print(*a, file=sys.stderr)
T0 = time.time()
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")

def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "", s)

FEAT = re.compile(r"\s*[\(\[]\s*(?:feat\.?|ft\.?|featuring|with)\b[^\)\]]*[\)\]]|\s+(?:feat\.?|ft\.?|featuring)\s.*$", re.I)
def tkey(t):
    return norm(FEAT.sub("", str(t or "")))

def main_artist(s):
    a = s["artist"]
    return a if a == "Bob Marley & The Wailers" else re.split(r"\s*(?:&|,)\s*", a)[0]

def artist_ok(found, s):
    """Exact artist: the returned artist equals the song's artist, or its first credited name is our main artist."""
    f = norm(found)
    if f in (norm(s["artist"]), norm(main_artist(s))): return True
    first = re.split(r"\s*(?:&|,| x | feat\.? | ft\.? )\s*", str(found or ""), flags=re.I)[0]
    return norm(first) == norm(main_artist(s))

def get_json(u, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout) as r:
        raw = r.read()
    if raw[:6].lower().startswith(b"<html") or b"Access Denied" in raw[:300]: raise PermissionError("access denied")
    return json.loads(raw)

_last = {"itunes": 0.0, "deezer": 0.0, "audius": 0.0}
def wait(k, gap):
    dt = time.time() - _last[k]
    if dt < gap: time.sleep(gap - dt)
    _last[k] = time.time()

def audius(s):
    wait("audius", 0.2)
    q = urllib.parse.quote(f"{main_artist(s)} {FEAT.sub('', s['title'])}")
    d = get_json(f"https://api.audius.co/v1/tracks/search?query={q}&app_name=olificec")
    for t in d.get("data", [])[:10]:
        u = t.get("user") or {}
        if u.get("is_verified") and norm(u.get("name")) == norm(main_artist(s)) and tkey(t.get("title")) == tkey(s["title"]) and t.get("is_streamable", True):
            return {"kind": "audius", "id": t["id"], "url": "https://audius.co" + (t.get("permalink") or ""), "by": u.get("name")}
    return None

DEEZER_ON = [os.environ.get("OLF_DEEZER", "1") == "1"]
def deezer(s):
    if not DEEZER_ON[0]: return None
    wait("deezer", DEEZER_GAP)
    q = urllib.parse.quote(f'artist:"{main_artist(s)}" track:"{FEAT.sub("", s["title"])}"')
    try: d = get_json(f"https://api.deezer.com/search?q={q}&limit=10")
    except (PermissionError, urllib.error.HTTPError) as e:
        if isinstance(e, urllib.error.HTTPError) and e.code != 403: raise
        DEEZER_ON[0] = False; log("deezer: access denied from this network (datacentre IP) - using iTunes instead"); return None
    for t in d.get("data", []):
        if artist_ok((t.get("artist") or {}).get("name"), s) and tkey(t.get("title")) == tkey(s["title"]) and t.get("readable", True):
            return {"kind": "deezer", "id": t["id"], "url": t.get("link") or f"https://www.deezer.com/track/{t['id']}"}
    return None

def itunes(s):
    wait("itunes", ITUNES_GAP)
    q = urllib.parse.urlencode({"term": f"{main_artist(s)} {FEAT.sub('', s['title'])}", "entity": "song", "limit": "15", "media": "music"})
    for i in range(3):
        try: d = get_json(f"https://itunes.apple.com/search?{q}"); break
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and i < 2: log("itunes limit, waiting"); time.sleep(30 + 30 * i); continue
            raise
    for t in d.get("results", []):
        if t.get("previewUrl") and artist_ok(t.get("artistName"), s) and tkey(t.get("trackName")) == tkey(s["title"]):
            return {"kind": "itunes", "id": t["trackId"], "preview": t["previewUrl"], "url": (t.get("trackViewUrl") or "").split("&uo=")[0].split("?uo=")[0]}
    return None

def main():
    cat = json.load(open(P("data", "catalog.json"), encoding="utf-8"))["songs"]
    fp = P("data", "audio-previews.json")
    try: store = json.load(open(fp, encoding="utf-8"))
    except Exception: store = {}
    pv = store.setdefault("songs", {})
    retry = (datetime.now(timezone.utc) - timedelta(days=RETRY_DAYS)).strftime("%Y-%m-%d")
    todo = []
    for s in cat:
        if s.get("kind") == "audio" or (s.get("audio") or {}).get("kind") in ("audiomack", "soundcloud"): continue
        slug = re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", s["artist"] + "-" + s["title"]).encode("ascii", "ignore").decode().lower()).strip("-"))[:90].strip("-")
        e = pv.get(slug)
        if e and (e.get("kind") or e.get("checked", "") > retry): continue
        todo.append((slug, s))
    log(f"songs to check: {len(todo)}")
    n = found = 0; by = {}
    for slug, s in todo[:MAX]:
        if time.time() - T0 > BUDGET: break
        hit = None
        for fn in (audius, deezer, itunes):
            try: hit = fn(s)
            except Exception as e: log(fn.__name__, s["artist"], "-", s["title"], e)
            if hit: break
        n += 1
        if hit: hit["checked"] = TODAY; pv[slug] = hit; found += 1; by[hit["kind"]] = by.get(hit["kind"], 0) + 1
        else: pv[slug] = {"checked": TODAY}
        if n % 25 == 0: save(store, fp)
    save(store, fp)
    tot = {}
    for e in pv.values():
        if e.get("kind"): tot[e["kind"]] = tot.get(e["kind"], 0) + 1
    print(json.dumps({"checked": n, "found": found, "found_by_source": by, "total_by_source": tot, "deezer_reachable": DEEZER_ON[0]}))

def save(store, fp):
    store["_note"] = ("Song previews for songs without an official Audiomack/SoundCloud player (scripts/find_previews.py). "
                      "Audius = full track from the artist's verified account; Deezer = track id only (fresh 30 s preview fetched at play time); "
                      "iTunes = 30 s preview link shown with the Listen on Apple Music badge. Ids and links only; no audio is stored.")
    store["updated"] = TODAY
    json.dump(store, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)

if __name__ == "__main__":
    main()
