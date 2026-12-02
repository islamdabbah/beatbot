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
ok(p["plan"][0] == "sound_repair" and p["plan"][1] == "vocal_engineering" and "arrangement" in p["plan"],
   "noisy off-maqam vocal, no parts -> repair FIRST, then tuning, arrangement included")
ok("ضوضاء" in " ".join(p["reasons"]["sound_repair"]), "repair reason names the noise")
ok("نغمة" in " ".join(p["reasons"]["sound_repair"]), "repair reason names the off-maqam notes")

# his 8:58-8:59 rule: repair (incl. pitch) -> tuning gate -> arrangement, always
p5 = SF.plan_stages({"vocal_audio": "v.wav", "vocal_noisy": True, "vocal_clipping": True, "vocal_off_maqam": 2})
ok(p5["plan"].index("sound_repair") < p5["plan"].index("vocal_engineering") < p5["plan"].index("arrangement"),
   "repair (noise+clipping+pitch) before tuning gate before arrangement")
ok("كليبينج" in " ".join(p5["reasons"]["sound_repair"]), "repair reason names the clipping")

p2 = SF.plan_stages({"vocal_audio": "v.wav", "vocal_processed": True,
                     "parts": {"lead": [(0, 60, 1)]},
                     "tracks": [{"part": "lead", "peak": 0.5, "rms": 0.1}],
                     "mix_peak": 0.5, "mastered": True, "master_lufs": -12.0})
ok("vocal_engineering" in p2["skipped"] and "sound_repair" in p2["skipped"] and "arrangement" in p2["skipped"],
   "clean processed vocal + existing arrangement -> tuning, repair and arrangement all skipped with reasons")
ok(p2["skipped"]["vocal_engineering"] and p2["skipped"]["arrangement"] and p2["skipped"]["sound_repair"],
   "skip reasons are Arabic text")

p3 = SF.plan_stages({"tracks": [{"part": "lead", "peak": 1.2, "rms": 0.2}]})
ok("vocal_engineering" in p3["skipped"] and "sound_repair" in p3["skipped"],
   "no vocal -> both vocal stages skipped")
ok("instrument_mixing" in p3["plan"] and "lead" in " ".join(p3["reasons"]["instrument_mixing"]),
   "clipping track -> per-instrument mix included, names the track")
ok(p["plan"] != p2["plan"] and p2["plan"] != p3["plan"], "different inputs produce different plans")

lst = SF.plan_list_ar(p)
ok(lst and lst[0].startswith("1. ") and "هندسة صوت" in lst[0], "plan_list_ar renders the planner plan numbered")

# vocal off-maqam is repaired (pitch included) before arrangement builds on it
# (hard constraint, strengthened by his 8:59 note: pitch repair is part of repair)
p4 = SF.plan_stages({"vocal_audio": "v.wav", "vocal_off_maqam": 2})
ok(p4["plan"].index("sound_repair") < p4["plan"].index("arrangement"),
   "off-maqam vocal is pitch-repaired before arrangement")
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

# ---- repair loop: re-runs until the sound is clean, before moving on (his 8:58) ----
callsR = []
def rep(c):
    callsR.append("sound_repair")
    if c.get("vocal_clipping"):
        c["vocal_clipping"] = False   # first pass fixes only the clipping
    else:
        c["vocal_noisy"] = False      # second pass fixes the noise
runnersR = {sid: (lambda c: None) for sid in ids}
runnersR["sound_repair"] = rep
ctxR = {"vocal_audio": "v.wav", "vocal_noisy": True, "vocal_clipping": True,
        "vocal_processed": True, "parts": {"lead": [(0, 60, 1)]},
        "tracks": [{"part": "lead", "peak": 0.5, "rms": 0.1}], "mix_peak": 0.5}
_, logR = SF.run_with_revisits(dict(ctxR), runnersR, plan=SF.plan_stages(ctxR)["plan"])
ok(callsR.count("sound_repair") == 2
   and any(e["stage"] == "sound_repair" and e["action"] == "rerun" for e in logR),
   "repair re-runs until clean (2 passes for 2 problems) before moving on")

# repair that never cleans is capped, logged, and the flow moves on honestly
runnersC = {sid: (lambda c: None) for sid in ids}
_, logC = SF.run_with_revisits({"vocal_audio": "v.wav", "vocal_noisy": True, "vocal_processed": True,
                                "parts": {"lead": [(0, 60, 1)]},
                                "tracks": [{"part": "lead", "peak": 0.5, "rms": 0.1}], "mix_peak": 0.5},
                               runnersC, plan=["sound_repair", "final_mix"], max_revisits=2)
ok(len([e for e in logC if e["action"] == "rerun" and e["stage"] == "sound_repair"]) == 2
   and any(e["action"] == "capped" and e["stage"] == "sound_repair" for e in logC),
   "repair that never cleans is capped and logged, flow continues with the caveat")

# adaptive: pitch repair runs and is verified before the tuning gate and arrangement
execP = []
def mkP(sid):
    def r(c):
        execP.append(sid)
        if sid == "sound_repair":
            c["vocal_off_maqam"] = 0
            c["vocal_notes"] = [60, 62]        # corrected onto Rast/C
        if sid == "arrangement":
            c["parts"] = {"lead": [(0, 60, 1)]}
            c["tracks"] = [{"part": "lead", "peak": 0.5, "rms": 0.1}]
        if sid == "final_mix":
            c["mix_peak"] = 0.5; c["mix_wav"] = "mix.wav"
        if sid == "master":
            c["mastered"] = True; c["master_lufs"] = -12.0
    return r
ctxP = {"vocal_audio": "v.wav", "vocal_off_maqam": 2, "vocal_notes": [60, 66],
        "maqam": "rast", "root": "C"}
_, logP = SF.run_adaptive(dict(ctxP), {sid: mkP(sid) for sid in ids})
ok(execP == ["sound_repair", "vocal_engineering", "arrangement", "final_mix", "master"],
   "adaptive: pitch repair verified clean before tuning gate and arrangement")

# if repair does NOT fix the notes, the repair check re-measures and flags them
execQ = []
def mkQ(sid):
    def r(c):
        execQ.append(sid)
        if sid == "sound_repair":
            c["vocal_off_maqam"] = 0           # runner CLAIMS fixed...
            # ...but leaves the out-of-maqam notes in place
    return r
ctxQ = {"vocal_audio": "v.wav", "vocal_off_maqam": 2, "vocal_notes": [60, 66],
        "maqam": "rast", "root": "C"}
_, logQ = SF.run_with_revisits(dict(ctxQ), {sid: mkQ(sid) for sid in ids},
                               plan=["sound_repair", "vocal_engineering"], max_revisits=1)
ok(any(e["stage"] == "sound_repair" and e["action"] in ("rerun", "capped") for e in logQ),
   "repair check re-measures notes and flags unfixed out-of-maqam notes")

print(f"ALL {n}")
