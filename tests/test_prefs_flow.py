import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["BEATBOT_PREFS"] = os.path.join(tempfile.mkdtemp(), "p.json")
from mixeldabbah import arrangement_flow as AF, prefs
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
out = tempfile.mkdtemp()
r, st, a = AF.step("عايز لحن حجاز على الري", None, out); ok(st["idea"]["style"] == "classic_tarab", "no history: default stays classic_tarab")
r, st, a = AF.step("التاني", st, out); ok(st["stage"] == "picked" and len(prefs.load()["events"]) == 1, "his pick is logged as accept")
r, st, a = AF.step("عايز لحن حجاز على الري مهرجان", None, out); r, st, a = AF.step("التاني", st, out)
r, st, a = AF.step("عايز لحن حجاز على الري مهرجان", None, out); r, st, a = AF.step("التالت", st, out)
r, st, a = AF.step("عايز لحن حجاز على الري", None, out); ok(st["idea"]["style"] == "mahragan", f"after repeated mahragan accepts the default moves to {st['idea']['style']}")
ok("اخترته أنا" in r, "reply still tells him the style was chosen by BeatBot")
r, st2, _ = AF.step("عايز لحن حجاز على الري طرب", None, out); ok(st2["idea"]["style"] == "classic_tarab", "a style he names always wins over prefs")
print("ALL", n)
