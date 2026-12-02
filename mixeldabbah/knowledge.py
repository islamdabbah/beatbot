"""Local knowledge base of arrangement rules. Plain JSON shipped INSIDE the plugin data folder
(ProgramData\\BeatBot\\knowledge.json); no internet at runtime. Every rule keeps its provenance:
  source_type: transcript | user_song | author_assumption | docs
  source: URL / video id / file name; status: verified_from_source | unverified
Rules are only APPLIED by the generator when status == verified_from_source or the user turned on
'use unverified rules'. Author assumptions are labelled so they are never presented as learned."""
import json, os

def _path():
    return os.environ.get("BEATBOT_KB") or os.path.join(os.environ.get("ProgramData", os.path.expanduser("~")), "BeatBot", "knowledge.json")

def load(path=None):
    try: return json.load(open(path or _path(), encoding="utf8"))
    except Exception: return {"rules": []}

def add_rule(style, topic, rule, source_type, source, status="unverified", path=None):
    assert source_type in ("transcript", "user_song", "author_assumption", "docs")
    d = load(path); r = {"style": style, "topic": topic, "rule": rule, "source_type": source_type, "source": source, "status": status}
    if r not in d["rules"]: d["rules"].append(r)
    p = path or _path(); os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(d, open(p, "w"), ensure_ascii=False, indent=1)
    return len(d["rules"])

def rules_for(style, include_unverified=False, path=None):
    return [r for r in load(path)["rules"] if r["style"] in (style, "*") and (include_unverified or r["status"] == "verified_from_source")]
