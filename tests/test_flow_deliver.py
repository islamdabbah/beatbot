"""Post-gate flow_deliver cmd (confirmed maqam gate -> adaptive stageflow -> track
summaries for the tracks screen). Engine-side tests; the C++ caller is untested."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import service, maqam as MQ

n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)

with tempfile.TemporaryDirectory() as d:
    r = service.handle({"cmd": "flow_deliver", "maqam": "rast", "root": "E",
                        "out": d, "dirs": []})
    ok(r["ok"] is True, "flow_deliver returns ok")
    man = r["manifest"]
    ok(man["maqam"] == "rast" and man["root"] == "E", "manifest carries the CONFIRMED maqam/root (his gate tap)")
    ok(os.path.exists(os.path.join(d, "manifest.json")), "manifest.json written to the out dir")
    ok(len(r["tracks"]) > 0, "track summaries non-empty")
    ok(all(t["name_ar"] for t in r["tracks"]), "every track has an Arabic name for the screen")
    ok(all("part" in t and "name" in t for t in r["tracks"]), "track rows carry part + ordered name")
    names_ar = [t["name_ar"] for t in r["tracks"]]
    ok(len(set(names_ar)) == len(names_ar), "Arabic track names are distinct rows")
    parts = [x["part"] for x in r["tracks"]]
    ok(parts.count("vocal") <= 1, "at most one vocal row (idempotent revisit loop, e2e catch)")
    # the stageflow actually planned and ran: plan lines in Arabic, MIDI files exist
    ok(len(man["plan"]) > 0, "adaptive plan lines present (what the progress screen shows)")
    mids = [f for f in os.listdir(d) if f.endswith(".mid")]
    ok(len(mids) > 0, "arrangement wrote MIDI tracks")
    # hard maqam constraint on the delivered MIDI (quarter-tone rast E included)
    from mixeldabbah.maqam_gate import check_midi
    chk = check_midi([os.path.join(d, f) for f in mids], "rast", "E")
    ok(chk["in_scale"] >= 0.999, f"delivered MIDI in maqam: {chk['in_scale']}")

    # default style is documented and applied when the needs screen feeds none
    ok(man["style"] == "mahragan", "default style mahragan (documented default)")
    r2 = service.handle({"cmd": "flow_deliver", "maqam": "kurd", "root": "D",
                         "style": "classic_tarab", "out": os.path.join(d, "b"), "dirs": []})
    ok(r2["manifest"]["style"] == "classic_tarab", "explicit style honoured")

    # missing or unknown maqam/root is a clean Arabic error, never a crash or a silent guess
    r3 = service.handle({"cmd": "flow_deliver", "out": d, "dirs": []})
    ok(r3["ok"] is False and "reply_ar" in r3, "missing maqam/root -> clean error, no crash")
    r4 = service.handle({"cmd": "flow_deliver", "maqam": "مش متأكد", "root": "",
                         "out": d, "dirs": []})
    ok(r4["ok"] is False and "reply_ar" in r4, "uncertain detection (مش متأكد) -> clean error")

print(f"ALL {n}")
