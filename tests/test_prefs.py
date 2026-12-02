import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import prefs as P
p = os.path.join(tempfile.mkdtemp(), "p.json"); n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
items = [{"style": "classic_tarab", "maqam": "hijaz", "bpm": 90}, {"style": "shaabi", "maqam": "hijaz", "bpm": 120}]
ok(P.rank(items, p) == items, "no data: order unchanged")
for _ in range(4): P.log("accept", items[1], p)
P.log("reject", items[0], p)
ok(P.rank(items, p)[0]["style"] == "shaabi", "accepted style ranks first")
ok(P.score({"style": "shaabi"}, p)[0] < 1.0, "smoothing keeps score bounded")
P.log("edit", {"style": "classic_tarab", "maqam": "kurd"}, p); ok(len(P.load(p)["events"]) == 6, "edit logged persistently")
ok(P.handle({"op": "rank", "items": items, "path": p})["ok"], "service handler")
print("ALL", n)
