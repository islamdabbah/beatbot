import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import stageflow as SF
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)

ids = [s["id"] for s in SF.STAGES]

def counting_runners(calls, populate=False):
    def mk(sid):
        def r(ctx):
            calls.append(sid)
            if populate:
                ctx.setdefault("parts", {"lead": [(0, 60, 1)]})
                ctx.setdefault("tracks", [{"part": "lead", "peak": 0.5, "rms": 0.1}])
                ctx.setdefault("mix_peak", 0.5)
        return r
    return {sid: mk(sid) for sid in ids}

# 1. fixed stage order matches his 8:20 voice note
ok(ids == ["vocal_engineering", "arrangement", "instrument_mixing", "final_mix", "master"],
   "stage order: vocal engineering -> arrangement -> per-instrument mix -> final mix -> master")
lst = SF.stage_list_ar()
ok(len(lst) == 5 and lst[0].startswith("1. هندسة صوت للصوت"), "panel list shows the stages with their steps in Arabic")

# 2. clean run: every stage once, in order, no revisits
calls = []
ctx, log = SF.run_with_revisits({}, counting_runners(calls, populate=True))
ok(calls == ids, "all stages ran once, in order")
ok(log == [], "no revisits when every check passes")

# 3. a failing earlier stage is re-run after later stages, logged, and capped
checks = {sid: (lambda ctx: (True, "")) for sid in ids}
checks["vocal_engineering"] = lambda ctx: (False, "الريفيرب مش قاعد صح مع التوزيع")
calls = []
ctx, log = SF.run_with_revisits({}, counting_runners(calls), checks=checks, max_revisits=2)
ok(calls.count("vocal_engineering") == 3, "vocal stage re-run exactly max_revisits extra times")
ok(calls[:2] == ["vocal_engineering"] * 2 and calls[2] == "arrangement" and calls.count("vocal_engineering") == 3, "failed stage re-runs after each completed stage until the cap")
ok(len([e for e in log if e["decision"] == "rerun"]) == 2, "two rerun decisions logged")
ok(any(e["decision"] == "capped" for e in log), "cap reached and logged instead of looping forever")

# 4. cap is a hard bound even when the stage never passes
calls2 = []
ctx, log = SF.run_with_revisits({}, counting_runners(calls2), checks=checks, max_revisits=1)
ok(calls2.count("vocal_engineering") == 2, "max_revisits=1 -> exactly one rerun")
ok(sum(1 for e in log if e["decision"] == "capped") >= 1, "capped afterwards")

# 5. default vocal check catches out-of-maqam notes after arrangement (his core rule)
ctx = {"vocal_notes": [60, 61, 62], "maqam": "rast", "root": 0}
vok, reason = SF.default_checks()["vocal_engineering"](ctx)
ok(not vok and "بره المقام" in reason, "vocal check flags out-of-maqam notes")
ctx2 = {"vocal_notes": [60, 62, 63.5], "maqam": "rast", "root": 0}   # C D E-half-flat: inside rast on C
ok(SF.default_checks()["vocal_engineering"](ctx2)[0], "in-maqam notes pass the vocal check")

print("ALL", n)
