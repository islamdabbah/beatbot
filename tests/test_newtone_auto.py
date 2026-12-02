import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import newtone_auto as NA
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)

# shift computation (tested logic)
sh = NA.compute_shifts([60.0, 64.0, 67.0], "rast", "C")
ok(sh[1]["cents"] == -50 and abs(sh[1]["to"] - 63.5) < 0.01, "E -> E half-flat = -50 cents in Rast/C")
ok(sh[0]["cents"] == 0 and sh[2]["cents"] == 0, "in-maqam notes do not move")

# takeover guard: click and key trigger, move never does
hits = []
g = NA.TakeoverGuard(lambda q: hits.append(q))
g._event("move"); g._event("move")
ok(not g.taken_over and not hits, "mouse move never triggers takeover")
g._event("click")
ok(g.taken_over and hits == [NA.TAKEOVER_QUESTION_AR], "real click pauses and asks the question")
g._event("key")
ok(len(hits) == 1, "takeover fires once")

# run() on Linux: must fall back cleanly with a session log, never half-apply
d = tempfile.mkdtemp()
r = NA.NewToneAuto(os.path.join(d, "sess")).run([60.0, 64.0], "rast", "C")
ok(r["fallback"] is True, "non-Windows -> automatic fallback to engine path")
ok(os.path.exists(r["session_log"]), "session log written for reporting")
ok(r["shifts"][1]["cents"] == -50, "fallback still carries the computed shifts for the engine path")
import json
steps = json.load(open(r["session_log"], encoding="utf-8"))
ok(any(s.get("step") == "fallback" for s in steps), "fallback reason recorded in the log")

# apply_shifts is honestly unimplemented-on-unknown-layout: raises StepFailed -> fallback
a = NA.NewToneAuto(d)
try:
    a.apply_shifts(None, sh)
    ok(False, "apply_shifts must not pretend to work")
except NA.StepFailed:
    ok(True, "apply_shifts falls back instead of faking")

print(f"ALL {n}")
