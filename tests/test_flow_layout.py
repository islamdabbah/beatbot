import os, sys, tempfile, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import layout, service
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
L = layout.order_tracks(["lead", "bass", "perc", "strings", "harmony", "mystery"], vocals=["v"])
names = [t["name"] for t in L]
ok(names[-1] == "Vocal" and L[-1]["kind"] == "vocal", "vocals are the bottom track")
ok(names[:2] == ["01 Percussion", "02 Bass"] and len({t["order"] for t in L}) == len(L), "music numbered 01.., unique order")
ok([t["part"] for t in L].count("lead") == 1, "one track per part, nothing stacked")
d = tempfile.mkdtemp(); st = None; acts = []
for m in ["عايز توزيع هادي", "مقام نهاوند على A", "3", "ميكس وماستر"]:
    r = service.handle({"cmd": "flow", "text": m, "state": st, "out": d, "dirs": [d]}); st = r["state"]; acts.append(r["action"])
ok(acts == [None, "options", None, "mix_master"], f"idea -> options -> pick -> mix_master ({acts})")
ok(all(os.path.isfile(os.path.join(d, "options", "option3", f)) for f in ("lead.mid", "bass.mid")), "option MIDI files written")
ok(st["picked"] == 3 and r["manifest"]["maqam"] == "nahawand" and r["manifest"]["layout"], "mix_master ran on the PICKED option, manifest has layout")
ok(os.path.isfile(os.path.join(d, "mix_master", "manifest.json")), "manifest written (no installed fx here: honest missing list)")
r = service.handle({"cmd": "flow", "text": "ميكس", "state": {"stage": "idea", "idea": {}, "options": [], "picked": None}, "out": d})
ok(r["action"] is None, "mix before any arrangement does not run")
def run(msgs, **kw):
    st, acts = None, []
    for m in msgs:
        r = service.handle({"cmd": "flow", "text": m, "state": st, "out": tempfile.mkdtemp(), "dirs": [d], **kw}); st = r["state"]; acts.append(r["action"])
    return acts, r
a, r = run(["مقام كرد على D", "1", "ميكس وماستر"], allow_mix=False)
ok(a == ["options", None, None] and "مفيش ميكس" in r["reply_ar"], "arrange-only refuses mix+master")
a, r = run(["مقام كرد على D", "2"], auto_mix=True)
ok(a == ["options", "mix_master"] and r["manifest"]["maqam"] == "kurd", "full mode: pick triggers mix+master automatically")
print("ALL", n)
