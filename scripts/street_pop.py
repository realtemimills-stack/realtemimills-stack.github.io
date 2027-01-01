#!/usr/bin/env python3
"""Olificec street-pop focus artists (data/street-pop.json): fill each artist up to 'cap' songs (25)
from their OWN official or label YouTube channels, with the catalogue's usual checks:
  - channel: the artist's verified channel (seed-artists.json / catalogue) or a verified-artist channel found by search,
    whose name matches the artist (chan_ok), or the artist's VEVO channel
  - title: says Official Video / Audio / Visualizer, no teasers, snippets, live, lyric or Shorts
  - oEmbed: the video is real, embeddable and owned by that same channel
Only the video id is stored; nothing is downloaded or re-hosted. Runs locally and daily in the discover workflow.
"""
import json, os, re, sys, time, urllib.request, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import discover_songs as D
from datetime import datetime, timezone

P = D.P; norm = D.norm; log = D.log
BUDGET = float(os.environ.get("OLF_SP_BUDGET", "300"))
T0 = time.time()
VEVO = {"asake": "AsakeVEVO", "olamide": "OlamideVEVO", "shallipopi": "ShallipopiVEVO"}

def channel_videos(cid, pages=int(os.environ.get("OLF_SP_PAGES", "8"))):
    """Titles + ids from the channel's Videos tab (first page + a few continuations)."""
    out = []
    try: h = D.get(f"https://www.youtube.com/channel/{cid}/videos")
    except Exception as e: log("videos tab", cid, e); return out, ""
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", h)
    if not m: return out, ""
    ver = (re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', h) or re.search(r'"clientVersion":"([^"]+)"', h))
    ver = ver.group(1) if ver else "2.20261222.00.00"
    name = (re.search(r'<meta property="og:title" content="([^"]+)"', h) or re.search(r"<title>(.*?) - YouTube</title>", h))
    chname = name.group(1) if name else ""
    data = json.loads(m.group(1))
    for _ in range(pages + 1):
        tok = None
        for k, v in walk(data):
            if k == "lockupViewModel" and v.get("contentType", "LOCKUP_CONTENT_TYPE_VIDEO") == "LOCKUP_CONTENT_TYPE_VIDEO":
                t = v.get("metadata", {}).get("lockupMetadataViewModel", {}).get("title", {}).get("content", "")
                if v.get("contentId") and t: out.append({"vid": v["contentId"], "title": t})
            elif k == "videoRenderer":
                t = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", []))
                if v.get("videoId") and t: out.append({"vid": v["videoId"], "title": t})
            elif k == "continuationCommand": tok = v.get("token")
        if not tok or time.time() - T0 > BUDGET: break
        try:
            body = json.dumps({"context": {"client": {"clientName": "WEB", "clientVersion": ver, "hl": "en"}}, "continuation": tok}).encode()
            req = urllib.request.Request("https://www.youtube.com/youtubei/v1/browse?prettyPrint=false", data=body,
                                         headers=dict(D.UA, **{"Content-Type": "application/json"}))
            data = json.loads(urllib.request.urlopen(req, timeout=25).read())
        except Exception as e: log("continuation", cid, e); break
    return out, chname

def oembed(vid):
    for i in range(3):
        oe = D.oembed(vid)
        if oe: return oe
        time.sleep(1.5 + 2 * i)
    return None

def co_artists(title, name):
    """'FOLA, Olamide - swagged out (Official Audio)' -> ['Olamide'] (credited artists besides this one, before the dash)."""
    parts = re.split(r"\s+[-–—|]\s+", title, maxsplit=1)
    if len(parts) < 2 or norm(name)[:5] not in norm(parts[0]): return []
    out = []
    for x in re.split(r"\s*(?:,|&|\s[xX]\s|\bfeat\.?|\bft\.?|\band\b)\s*", parts[0]):
        x = x.strip(" .")
        if x and norm(x) != norm(name) and norm(name) not in norm(x) and len(x) <= 30 and not re.search(r"pubg|mobile|official|sessions", x, re.I): out.append(x)
    return out

def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("lockupViewModel", "videoRenderer", "continuationCommand"): yield k, v
            else: yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)

def main():
    cfg = json.load(open(P("data", "street-pop.json"), encoding="utf-8"))
    cap = int(cfg.get("cap", 25))
    cat_p = P("data", "catalog.json"); cat = json.load(open(cat_p, encoding="utf-8")); songs = cat["songs"]
    seeds = json.load(open(P("data", "seed-artists.json"), encoding="utf-8"))
    try: chcache = json.load(open(P("data", "channels.json"), encoding="utf-8"))
    except Exception: chcache = {}
    split = lambda a: re.split(r"\s*(?:&|,)\s*", a)
    have_src = {s.get("src") for s in songs}
    owners = {}
    for s in songs: owners.setdefault(D.tbase(s["title"]), []).append(s["artist"])
    now = datetime.now(timezone.utc); report = {}
    names = [a for sec in cfg["sections"] for a in sec["artists"]]
    for a in names:
        name = a["name"]; n = norm(name)
        mine = [s for s in songs if n in [norm(x) for x in split(s["artist"])]]
        keys = {D.tbase(s["title"]) for s in mine}
        seed = next((x for x in seeds["artists"] if norm(x.get("name", "")) == n), None)
        cids = list((seed or {}).get("yt") or [])
        for s in mine:  # channels already verified in the catalogue (incl. VEVO)
            cu, ch = s.get("channel_url", ""), s.get("channel", "")
            if ch and D.chan_ok(name, ch) and cu:
                cid = D.channel_id(cu, chcache)
                if cid and cid not in cids: cids.append(cid)
        if not cids:
            cid = D.yt_official_channel(name)
            if cid: cids.append(cid); log("found channel", name, cid)
        if seed is None:
            seed = {"name": name, "yt": cids, "genre": "Street-hop", "region": "Naija", "source": "youtube-verified", "emerging": True}
            if cids: seeds["artists"].append(seed)
        seed["cap"] = cap; seed["street_pop"] = True
        if cids: seed["yt"] = list(dict.fromkeys((seed.get("yt") or []) + cids))
        genre = next((s["genre"] for s in mine), seed.get("genre") or "Street-hop"); region = next((s.get("region") for s in mine), "Naija")
        room = cap - len(mine); added = 0
        if room > 0 and time.time() - T0 < BUDGET:
            cands, seen = [], set()
            for cid in cids[:3]:
                vids, chname = channel_videos(cid)
                for e in D.feed_entries(cid): vids.append({"vid": e["vid"], "title": e["title"]}); chname = chname or e["channel"]
                for v in vids:
                    if v["vid"] in seen or v["vid"] in have_src: continue
                    seen.add(v["vid"])
                    if D.OFFICIAL.search(v["title"]) and not D.SKIP.search(v["title"]): cands.append(dict(v, cid=cid, chname=chname))
            with cf.ThreadPoolExecutor(3) as ex:
                oes = dict(zip([c["vid"] for c in cands], ex.map(lambda c: oembed(c["vid"]), cands)))
            for c in cands:
                if room <= 0: break
                oe = oes.get(c["vid"])
                if not oe: continue
                ch = oe.get("author_name", "")
                if not (D.chan_ok(name, ch) or norm(ch) == norm(VEVO.get(n, "-"))): continue  # must be the artist's own / VEVO channel
                if c["chname"] and norm(ch) != norm(c["chname"]) and not (norm(ch).endswith("vevo") and D.chan_ok(name, ch)): continue  # own channel, or the artist's VEVO shown on it
                raw = oe.get("title") or c["title"]
                t = re.sub(r"\s{2,}", " ", re.sub(r"\s*\b(visuali[sz]er|lyric video|music video)\b", "", D.clean_title(raw, name), flags=re.I)).strip()
                if len(t) < 2: continue
                co = [x for x in co_artists(raw, name) if norm(x) not in norm(t)]
                if co:
                    m = re.search(r"\(feat\. ([^)]*)\)$", t)
                    t = (t[:m.start()].rstrip() + f" (feat. {m.group(1)}, {', '.join(co)})") if m else f"{t} (feat. {', '.join(co)})"
                tb = D.tbase(t)
                if tb in keys or any(norm(split(o)[0]) in norm(c["title"]) and norm(split(o)[0]) != n for o in owners.get(tb, [])): continue
                rank = max([s.get("rank", 0) for s in songs] + [100]) + 1
                s = {"artist": name, "title": t, "genre": genre, "region": region, "kind": "youtube", "src": c["vid"], "channel": ch,
                     "channel_url": oe.get("author_url") or f"https://www.youtube.com/channel/{c['cid']}", "cover": f"https://i.ytimg.com/vi/{c['vid']}/hqdefault.jpg",
                     "desc": "", "links": {"YouTube": f"https://www.youtube.com/watch?v={c['vid']}"}, "origin": "curated", "promote": False, "featured": False,
                     "download": "", "rank": rank, "auto": True, "found": now.strftime("%Y-%m-%d"), "seed": "street-pop"}
                songs.append(s); have_src.add(c["vid"]); keys.add(tb); owners.setdefault(tb, []).append(name); room -= 1; added += 1
        report[name] = {"songs": cap - room if room < cap else len(mine) + added, "added": added, "channels": cids}
        report[name]["songs"] = len(mine) + added
        log("street-pop", name, "songs", report[name]["songs"], "added", added, "channels", cids)
    json.dump(cat, open(cat_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(seeds, open(P("data", "seed-artists.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(chcache, open(P("data", "channels.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    print(json.dumps({k: (v["songs"], v["added"]) for k, v in report.items()}))

if __name__ == "__main__":
    main()
