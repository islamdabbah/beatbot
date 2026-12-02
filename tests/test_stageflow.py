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

# ---- planner: different material -> different plans ----
p = SF.plan_stages({"vocal_audio": "v.wav", "vocal_noisy": True, "vocal_off_maqam": 3})
ok(p["plan"][0] == "vocal_engineering" and "arrangement" in p["plan"],
   "noisy off-maqam vocal, no parts -> vocal first, arrangement included")
ok("تنضيف" in " ".join(p["reasons"]["vocal_engineering"]) or "ضوضاء" in " ".join(p["reasons"]["vocal_engineering"]),
   "vocal reason names the noise")

p2 = SF.plan_stages({"vocal_audio": "v.wav", "vocal_processed": True,
                     "parts": {"lead": [(0, 60, 1)]},
                     "tracks": [{"part": "lead", "peak": 0.5, "rms": 0.1}],
                     "mix_peak": 0.5, "mastered": True, "master_lufs": -12.0})
ok("vocal_engineering" in p2["skipped"] and "arrangement" in p2["skipped"],
   "clean processed vocal + existing arrangement -> both skipped with reasons")
ok(p2["skipped"]["vocal_engineering"] and p2["skipped"]["arrangement"], "skip reasons are Arabic text")

p3 = SF.plan_stages({"tracks": [{"part": "lead", "peak": 1.2, "rms": 0.2}]})
ok("vocal_engineering" in p3["skipped"], "no vocal -> vocal stage skipped")
ok("instrument_mixing" in p3["plan"] and "lead" in " ".join(p3["reasons"]["instrument_mixing"]),
   "clipping track -> per-instrument mix included, names the track")
ok(p["plan"] != p2["plan"] and p2["plan"] != p3["plan"], "different inputs produce different plans")

lst = SF.plan_list_ar(p)
ok(lst and lst[0].startswith("1. ") and "هندسة صوت" in lst[0], "plan_list_ar renders the planner plan numbered")

# vocal off-maqam is corrected before arrangement builds on it (hard constraint)
p4 = SF.plan_stages({"vocal_audio": "v.wav", "vocal_off_maqam": 2})
ok(p4["plan"].index("vocal_engineering") < p4["plan"].index("arrangement"),
   "off-maqam vocal is corrected before arrangement")

# ---- revisit loop over the planner's plan ----
calls = []
ctx = {"parts": {"lead": [(0, 60, 1)]}, "tracks": [{"part": "lead", "peak": 0.5, "rms": 0.1}],
       "mix_peak": 0.5, "vocal_notes": []}
_, log = SF.run_with_revisits(dict(ctx), counting_runners(calls), plan=SF.plan_stages(ctx)["plan"])
ok(log == [], "clean run -> zero revisits")

# a stage that keeps failing is re-run exactly max_revisits times, then capped
calls2 = []
def bad_arrange(c):
    calls2.append("arrangement"); c["parts"] = {}   # always produces an empty arrangement
runners = counting_runners([], populate=True); runners["arrangement"] = bad_arrange
c2 = {"vocal_notes": []}
_, log2 = SF.run_with_revisits(c2, runners, plan=["arrangement", "final_mix", "master"])
reruns = [e for e in log2 if e["action"] == "rerun"]
ok(len(reruns) == 2 and len([e for e in log2 if e["action"] == "capped"]) == 1,
   "failing stage re-runs exactly the cap, then capped and logged")

# vocal check catches out-of-maqam notes introduced later
calls3 = []
def poison(c):
    calls3.append("x"); c["vocal_notes"] = [60, 66]   # 66 is outside Rast/C
c3 = {"maqam": "rast", "root": "C", "vocal_notes": [60, 62]}
runners3 = {sid: (lambda c: None) for sid in ids}
runners3["arrangement"] = poison
_, log3 = SF.run_with_revisits(c3, runners3, plan=["vocal_engineering", "arrangement"])
ok(any(e["stage"] == "vocal_engineering" for e in log3),
   "vocal check flags out-of-maqam notes after a later stage")

# ---- adaptive run: re-plans after each stage as material appears ----
exec_order = []
def mk(sid):
    def r(c):
        exec_order.append(sid)
        if sid == "arrangement":
            c["parts"] = {"lead": [(0, 60, 1)]}
            c["tracks"] = [{"part": "lead", "peak": 0.5, "rms": 0.1}]
        if sid == "final_mix":
            c["mix_peak"] = 0.5; c["mix_wav"] = "mix.wav"
        if sid == "master":
            c["mastered"] = True; c["master_lufs"] = -12.0
    return r
ad_ctx = {"vocal_notes": []}
_, adlog = SF.run_adaptive(ad_ctx, {sid: mk(sid) for sid in ids})
ok(exec_order == ["arrangement", "final_mix", "master"],
   "adaptive: balanced single track -> per-instrument mixing skipped mid-run, order heuristic")

exec2 = []
def mk2(sid):
    def r(c):
        exec2.append(sid)
        if sid == "arrangement":
            c["parts"] = {"lead": [(0, 60, 1)], "bass": [(0, 40, 1)]}
            c["tracks"] = [{"part": "lead", "peak": 1.1, "rms": 0.2}, {"part": "bass", "peak": 0.5, "rms": 0.1}]
        if sid == "instrument_mixing":
            c["tracks"] = [{"part": "lead", "peak": 0.8, "rms": 0.2}, {"part": "bass", "peak": 0.5, "rms": 0.1}]
        if sid == "final_mix":
            c["mix_peak"] = 0.6; c["mix_wav"] = "mix.wav"
        if sid == "master":
            c["mastered"] = True; c["master_lufs"] = -11.0
    return r
_, adlog2 = SF.run_adaptive({"vocal_notes": []}, {sid: mk2(sid) for sid in ids})
ok(exec2 == ["arrangement", "instrument_mixing", "final_mix", "master"],
   "adaptive: clipping track discovered after arrangement -> instrument mixing inserted BEFORE final mix")

# adaptive revisit still capped
exec3 = []
def mk3(sid):
    def r(c):
        exec3.append(sid)
        c["parts"] = {}   # arrangement always fails
    return r
r3 = {sid: (lambda c: None) for sid in ids}; r3["arrangement"] = mk3("arrangement")
_, adlog3 = SF.run_adaptive({"vocal_notes": []}, r3, max_revisits=2)
ok(len([e for e in adlog3 if e["action"] == "rerun"]) == 2 and any(e["action"] in ("capped", "hard_capped") for e in adlog3),
   "adaptive: revisit cap still holds")

print(f"ALL {n}")
