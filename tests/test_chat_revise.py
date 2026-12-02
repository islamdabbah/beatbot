import os, sys, json, tempfile, hashlib
os.environ["BEATBOT_PREFS"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import arrangement_flow as AF, faq
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
out = tempfile.mkdtemp(); st = AF.new_state()
rep, st, act = AF.step("عايز مقام حجاز على D ستايل شعبي", st, out); ok(act == "options", "idea -> options")
rep, st, act = AF.step("الشكل 2", st, out, allow_mix=True); ok(st["stage"] == "picked", "picked option 2")
d = st["options"][1]["dir"]
h = lambda: {f: hashlib.md5(open(os.path.join(d, f), "rb").read()).hexdigest() for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))}
before = h()
rep, st, act = AF.step("الباص مش حلو", st, out); print(rep); after = h()
chg = [f for f in after if after[f] != before[f]]
ok(chg == ["bass.mid"], f"only bass.mid changed on disk: {chg}")
json.dumps(st); ok(True, "state stays JSON-serializable")
before = h(); rep, st, act = AF.step("الاورج زحمه اوي", st, out); after = h()
ok([f for f in after if after[f] != before[f]] == ["harmony.mid"], "'الاورج زحمه' (no hamza, ta marbuta typo) changes only harmony.mid")
rep, st, act = AF.step("الحاجه دي مش حلوه", st, out); print(rep); ok(rep == AF.FALLBACK_AR or "تراك" in rep or "أنهي" in rep, "complaint without track -> asks which track (no guess)")
rep, st, act = AF.step("طيب خلي الدنيا اروع", st, out); ok(rep == AF.FALLBACK_AR, "unparseable -> honest Arabic fallback")
rep, st, act = AF.step("ازاي اعدل تراك؟", st, out); ok("اسم التراك" in rep, "how-to question answered offline")
rep, st, act = AF.step("ازاي اعمل ميكس", st, out); print(act)
ok(faq.answer("ازاي الاوتوتيون شغال")[:6] != "" and faq.answer("xyz qqq") is None, "faq: match and no-match")
print("ALL", n)
