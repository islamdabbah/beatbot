import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import reference_flow as RF, service
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
fake = lambda q: None if "نادر" in q else {"title": "Song " + q[:12], "url": "https://youtu.be/x", "embed_url": "https://www.youtube.com/embed/x", "id": "x"}
r = RF.propose("بحبك يا حمار", None, fake)
ok(r["action"] == "play" and r["state"]["stage"] == "confirm" and "«" in r["reply_ar"], "propose shows the name and asks to play + confirm")
r2 = RF.step("ايوه", r["state"], fake); ok(r2["action"] == "confirmed" and r2["reference"]["title"].startswith("Song"), "yes -> confirmed")
ok("مقام تراكك" in r2["reply_ar"], "confirmation restates: maqam comes from his track")
r3 = RF.step("لا", r["state"], fake); ok(r3["state"]["stage"] == "ask_own" and r3["action"] is None and r3["state"]["confirmed"] is None, "no -> asks for his own, nothing confirmed")
r4 = RF.step("https://www.youtube.com/watch?v=abc", r3["state"], fake); ok(r4["action"] == "confirmed" and r4["play"], "his own link -> confirmed and shown")
r5 = RF.step("C:\\music\\ref.wav", r3["state"], fake); ok(r5["action"] == "confirmed" and r5["reference"]["file"].endswith("ref.wav"), "his own audio file accepted")
r6 = RF.step("ممم", r["state"], fake); ok(r6["action"] is None and r6["state"]["stage"] == "confirm", "unclear answer re-asks, never auto-confirms")
r7 = RF.propose("نادر", None, fake); ok(r7["state"]["stage"] == "ask_own" and r7["action"] is None, "not found -> asks for another")
ok(RF.step("اه", None, fake)["action"] is None, "yes without a proposal does nothing")
rr = service.handle({"cmd": "ref", "text": "لا", "state": r["state"]}); ok(rr["ok"] and rr["state"]["stage"] == "ask_own", "service ref cmd")
print("ALL", n)
