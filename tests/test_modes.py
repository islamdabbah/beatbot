import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import modes, service
n=0
def ok(c,m):
    global n; n+=1; print(("PASS " if c else "FAIL ")+m)
    if not c: sys.exit(1)
ok(modes.plan("full")["steps"][-1]=="master_chain","full ends with master")
ok("mix_chain" not in modes.plan("arrange")["steps"],"arrange has no mix")
q=modes.plan("sound_eng","quran"); ok(q["ok"] and "tuning" not in q["steps"] and "cleanup" in q["steps"],"quran sound_eng: no tuning")
ok(not modes.plan("full","quran")["ok"] and not modes.plan("arrange","quran")["ok"],"quran refuses arrange/full")
mm=modes.plan("mix_master","quran"); ok(mm["ok"] and not set(mm["steps"])&modes.FORBIDDEN_FOR_QURAN,"quran mix_master safe")
ok("arrange" not in modes.plan("full","podcast")["steps"],"podcast skips arrangement")
r=service.handle({"cmd":"chat","text":"عايز تنظيف لتلاوة قرآن"}); ok(r["intent"]=="set_mode" and r["mode"]=="sound_eng" and r["content"]=="quran","chat sets quran sound_eng")
ok(service.handle({"cmd":"plan","mode":"nope"})["ok"] is False,"bad mode rejected")
ok(service.handle({"cmd":"chat","text":"مقام"})["intent"]=="report_maqam","old intents still work")
print("ALL",n)
