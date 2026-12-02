"""Local taste ranking. Logs accept/reject/edit events and ranks future options with
smoothed counts (Laplace). This is NOT model training: it is a small frequency table
kept in %ProgramData%\\BeatBot\\prefs.json (or BEATBOT_PREFS). Works offline, no deps."""
import json, os, time
FEATS = ("style", "maqam", "tempo_bucket", "density", "reference")
W = {"accept": 1.0, "edit": 0.5, "reject": -1.0}

def _path():
    return os.environ.get("BEATBOT_PREFS") or os.path.join(os.environ.get("ProgramData", os.path.expanduser("~")), "BeatBot", "prefs.json")

def tempo_bucket(bpm):
    return None if not bpm else ("slow" if bpm < 80 else "mid" if bpm < 110 else "fast" if bpm < 140 else "very_fast")

def load(path=None):
    try: return json.load(open(path or _path()))
    except Exception: return {"events": []}

def log(kind, item, path=None):
    """kind accept|reject|edit; item dict with any of FEATS (tempo -> bpm)."""
    assert kind in W
    d = load(path); it = {k: item.get(k) for k in FEATS}
    if item.get("bpm") and not it["tempo_bucket"]: it["tempo_bucket"] = tempo_bucket(item["bpm"])
    d["events"].append({"t": int(time.time()), "kind": kind, **it})
    p = path or _path(); os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(d, open(p, "w"), ensure_ascii=False)
    return len(d["events"])

def score(item, path=None, d=None):
    d = d or load(path); sc, n = 0.0, 0
    it = dict(item)
    if it.get("bpm") and not it.get("tempo_bucket"): it["tempo_bucket"] = tempo_bucket(it["bpm"])
    for f in FEATS:
        v = it.get(f)
        if v is None: continue
        pos = sum(W[e["kind"]] for e in d["events"] if e.get(f) == v)
        cnt = sum(1 for e in d["events"] if e.get(f) == v)
        sc += pos / (cnt + 2.0); n += cnt                   # smoothing: few events stay near 0
    return sc, n

def rank(items, path=None):
    d = load(path)
    return sorted(items, key=lambda i: -score(i, d=d)[0])

def handle(req):
    c = req.get("op")
    if c == "log": return {"ok": True, "events": log(req["kind"], req["item"], req.get("path"))}
    if c == "rank": return {"ok": True, "ranked": rank(req["items"], req.get("path"))}
    return {"ok": False, "error": "op must be log|rank"}
