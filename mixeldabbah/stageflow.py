"""Adaptive stage planner + bounded revisit loop (his 8:30 voice note: NO fixed order —
the plugin thinks like a top-tier sound engineer, looks at the material and decides what
each part needs and in what order, skipping what is not needed).
His 8:58-8:59 voice notes add one structural rule: after analysis the plugin repairs
EVERYTHING wrong in the sound first — noise, clipping, and out-of-tune/out-of-maqam
notes (pitch repair via the engine route; NewTone automation is the alternative route,
untested until it runs on his PC) — and keeps repairing until the sound is clean
(bounded revisit loop) BEFORE the maqam/autotune confirm screen and before arrangement.
The default flow (repair -> vocal tuning -> arrangement -> per-instrument mix -> final
mix -> master) is the planner's STARTING HEURISTIC, not a constraint. The revisit loop
stays: after each planned stage, earlier stages' checks re-run against the new context;
a stage that fails is re-run (bounded per stage by max_revisits), and every decision is
logged with its Arabic reason for the chat panel. The 'اللي هيتنفذ بالترتيب' panel
shows the PLAN."""

# catalog of known stages (ids, Arabic names, step descriptions). The planner picks
# from this catalog; it never invents stages the code cannot run.
STAGES = [
    {"id": "sound_repair", "name_ar": "هندسة صوت",
     "steps_ar": ["تنضيف", "إصلاح كليبينج", "تصحيح النغمات النشاز"]},
    {"id": "vocal_engineering", "name_ar": "تظبيط الصوت",
     "steps_ar": ["أوتوتيون على المقام", "ريفيرب", "ديلاي", "كومبريسور"]},
    {"id": "arrangement", "name_ar": "توزيع",
     "steps_ar": ["توزيع (MIDI)"]},
    {"id": "instrument_mixing", "name_ar": "ميكس كل آلة لوحدها",
     "steps_ar": ["ميكس", "إيقاع"]},
    {"id": "final_mix", "name_ar": "ميكس نهائي",
     "steps_ar": ["ميكس"]},
    {"id": "master", "name_ar": "ماستر",
     "steps_ar": ["ماستر"]},
]
_BY_ID = {s["id"]: s for s in STAGES}
HEURISTIC_ORDER = [s["id"] for s in STAGES]   # sensible default flow, not a constraint


def analyze_context(ctx):
    """Derive the material facts the planner reasons over, from whatever ctx carries.
    Every fact defaults to 'unknown' (None) and unknown never forces a stage."""
    tracks = ctx.get("tracks") or []
    return {
        "has_vocal": bool(ctx.get("vocal_notes") or ctx.get("vocal_wav") or ctx.get("vocal_audio")),
        "vocal_noisy": ctx.get("vocal_noisy"),
        "vocal_clipping": ctx.get("vocal_clipping"),
        "vocal_off_maqam": ctx.get("vocal_off_maqam"),          # count of out-of-maqam notes, if measured
        "vocal_processed": bool(ctx.get("vocal_processed")),
        "has_parts": bool(ctx.get("parts")),
        "tracks": tracks,
        "n_tracks": len(tracks),
        "tracks_unbalanced": [t["part"] for t in tracks
                              if t.get("peak", 0) > 0.98 or t.get("rms", 0) < 1e-5],
        "has_mix": ctx.get("mix_peak") is not None or ctx.get("mix_wav"),
        "mix_peak": ctx.get("mix_peak"),
        "master_lufs": ctx.get("master_lufs"),
        "mastered": ctx.get("mastered", False),
    }


def plan_stages(ctx):
    """Look at the material and decide the needed treatments and their order.
    Returns {"plan": [stage ids in order], "reasons": {id: [Arabic reasons]},
             "skipped": {id: Arabic reason}}. Deterministic and explainable: every
    included or skipped stage carries its reason for the chat panel."""
    a = analyze_context(ctx)
    from . import maqam as MQ  # noqa: F401  (maqam fit is judged via vocal_off_maqam)
    reasons, skipped, want = {}, {}, set()

    # 1) sound repair FIRST (his 8:58-8:59 notes): fix every detected problem in the
    # sound — noise, clipping, and out-of-tune/out-of-maqam notes — before the
    # maqam/autotune confirm gate and before anything builds on the vocal.
    if a["has_vocal"]:
        rr = []
        if a["vocal_noisy"]:
            rr.append("التسجيل فيه ضوضاء محتاج تنضيف")
        if a["vocal_clipping"]:
            rr.append("التسجيل فيه كليبينج محتاج إصلاح")
        if a["vocal_off_maqam"]:
            rr.append(f"في {a['vocal_off_maqam']} نغمة بره المقام محتاجة تصحيح")
        if rr:
            want.add("sound_repair"); reasons["sound_repair"] = rr
        else:
            skipped["sound_repair"] = "الصوت نضيف، مفيش مشاكل محتاجة إصلاح"
    else:
        skipped["sound_repair"] = "مفيش صوت بشري في الشغل ده"

    # 2) vocal tuning (the maqam/autotune gate's stage): only if there IS a vocal that
    # needs tuning or space FX. Pitch REPAIR already happened in sound_repair.
    if a["has_vocal"]:
        r = []
        if a["vocal_off_maqam"]:
            r.append(f"أوتوتيون على المقام بعد تصحيح {a['vocal_off_maqam']} نغمة")
        if not a["vocal_processed"] and not r:
            r.append("الصوت لسه ما اتظبطش (ريفيرب/ديلاي/كومبريسور)")
        if r:
            want.add("vocal_engineering"); reasons["vocal_engineering"] = r
        else:
            skipped["vocal_engineering"] = "الصوت متظبط وعلى المقام، مش محتاج تدخل"
    else:
        skipped["vocal_engineering"] = "مفيش صوت بشري في الشغل ده"

    # 3) arrangement: skip when parts already exist
    if a["has_parts"]:
        skipped["arrangement"] = "التوزيع موجود خلاص"
    else:
        want.add("arrangement"); reasons["arrangement"] = ["مفيش توزيع لسه"]

    # 4) per-instrument mixing: needed when several tracks or any unbalanced one
    if a["n_tracks"] >= 2 or a["tracks_unbalanced"]:
        want.add("instrument_mixing")
        reasons["instrument_mixing"] = ([f"تراكات محتاجة تظبيط: {'، '.join(a['tracks_unbalanced'])}"]
                                        if a["tracks_unbalanced"] else [f"{a['n_tracks']} تراكات محتاجة توازن"])
    else:
        skipped["instrument_mixing"] = "مفيش تراكات كفاية تتماكس لوحدها"

    # 5) final mix: only when something rendered/exists to sum
    if a["has_mix"] or a["n_tracks"] >= 1 or "arrangement" in want:
        want.add("final_mix")
        reasons["final_mix"] = (["الميكس بيشتّم (peak عالي)"] if (a["mix_peak"] or 0) > 0.98
                                else ["تجميع التراكات في ميكس واحد"])
    else:
        skipped["final_mix"] = "مفيش صوت يتعمله ميكس"

    # 6) master: only over a mix; skip if already mastered in range
    if a["mastered"] and a["master_lufs"] is not None and -16.0 <= a["master_lufs"] <= -8.0:
        skipped["master"] = f"الماستر متظبط خلاص ({a['master_lufs']:.1f} LUFS)"
    elif "final_mix" in want or a["has_mix"]:
        want.add("master")
        reasons["master"] = ([f"الماستر {a['master_lufs']:.1f} LUFS بره المدى"]
                             if a["master_lufs"] is not None and not (-16.0 <= a["master_lufs"] <= -8.0)
                             else ["لمسة أخيرة على الميكس"])
    else:
        skipped["master"] = "مفيش ميكس يتعمله ماستر"

    # order: heuristic default, with one engineer's rule that overrides it —
    # a vocal that is off-maqam MUST be repaired (pitch included) before arrangement
    # builds on it (the maqam+tonic of his vocal is a hard constraint everywhere),
    # and repair always precedes the tuning gate (his 8:58-8:59 notes).
    plan = [sid for sid in HEURISTIC_ORDER if sid in want]
    return {"plan": plan, "reasons": reasons, "skipped": skipped}


def plan_list_ar(plan_result):
    """What the 'اللي هيتنفذ بالترتيب' panel shows: the planner's own plan."""
    out = []
    for i, sid in enumerate(plan_result["plan"], 1):
        s = _BY_ID[sid]
        out.append(f"{i}. {s['name_ar']} ({'، '.join(s['steps_ar'])})")
    return out


def stage_list_ar():
    """Full default flow (all five stages) — used only where the whole chain is wanted."""
    return [f"{i}. {s['name_ar']} ({'، '.join(s['steps_ar'])})" for i, s in enumerate(STAGES, 1)]


def default_checks():
    """Per-stage acceptance checks against the CURRENT context (they see later stages' output).
    Each returns (ok, reason_ar). reason_ar is used in the revisit log and the chat."""
    from . import maqam as MQ

    def repair_ok(ctx):
        # the repair loop's gate (his 8:58-8:59 notes): sound must be CLEAN — no noise,
        # no clipping, no out-of-maqam notes left — before tuning and arrangement.
        problems = []
        if ctx.get("vocal_noisy"):
            problems.append("ضوضاء")
        if ctx.get("vocal_clipping"):
            problems.append("كليبينج")
        if ctx.get("vocal_off_maqam"):
            problems.append(f"{ctx['vocal_off_maqam']} نغمة بره المقام")
        else:
            notes = ctx.get("vocal_notes") or []
            maqam, root = ctx.get("maqam"), ctx.get("root")
            if notes and maqam and root:
                bad = [n for n in notes if abs(MQ.snap_to_maqam(n, maqam, root) - n) > 0.15]
                if bad:
                    problems.append(f"{len(bad)} نغمة نشاز")
        if problems:
            return False, f"الصوت لسه فيه: {'، '.join(problems)}"
        return True, ""

    def vocal_ok(ctx):
        notes = ctx.get("vocal_notes") or []
        if not notes:
            return True, ""
        maqam, root = ctx.get("maqam"), ctx.get("root")
        bad = [n for n in notes if abs(MQ.snap_to_maqam(n, maqam, root) - n) > 0.15]
        if bad:
            return False, f"لقيت {len(bad)} نغمة في الصوت بره المقام بعد التوزيع"
        return True, ""

    def arrangement_ok(ctx):
        parts = ctx.get("parts") or {}
        if not any(parts.get(k) for k in parts):
            return False, "التوزيع طلع فاضي"
        return True, ""

    def instrument_mix_ok(ctx):
        bad = [t["part"] for t in ctx.get("tracks", [])
               if t.get("peak", 0) > 0.98 or t.get("rms", 0) < 1e-5]
        if bad:
            return False, f"تراكات محتاجة إعادة ميكس: {'، '.join(bad)}"
        return True, ""

    def final_mix_ok(ctx):
        peak = ctx.get("mix_peak", 0.0)
        if peak > 0.98:
            return False, "الميكس النهائي بيشتّم (peak عالي)"
        return True, ""

    def master_ok(ctx):
        lufs = ctx.get("master_lufs")
        if lufs is not None and not (-16.0 <= lufs <= -8.0):
            return False, f"الماستر طلع {lufs:.1f} LUFS بره المدى"
        return True, ""

    return {"sound_repair": repair_ok, "vocal_engineering": vocal_ok, "arrangement": arrangement_ok,
            "instrument_mixing": instrument_mix_ok, "final_mix": final_mix_ok,
            "master": master_ok}


def run_adaptive(ctx, stage_runners, checks=None, max_revisits=2, emit=None):
    """The engineer thinking on its own (his 8:30 note): start from the planner's plan,
    re-plan after EVERY stage against the new material — skip stages that turn out
    unneeded, add ones that turn out needed — while the bounded revisit loop keeps
    re-checking earlier work. Every skip/add/rerun is announced with its Arabic reason.
    Returns (ctx, log)."""
    say = emit or (lambda m: None)
    checks = checks or default_checks()
    names = {s["id"]: s["name_ar"] for s in STAGES}
    log, done, capped, revisits = [], [], set(), {}
    announced_skips = set()

    def announce_skips(pl):
        for sid, why in pl["skipped"].items():
            if sid not in done and sid not in announced_skips:
                announced_skips.add(sid)
                say(f"هعدّي {names[sid]}: {why}")

    pl = plan_stages(ctx)
    announce_skips(pl)
    queue = list(pl["plan"])
    for i, line in enumerate(plan_list_ar(pl), 1):
        say(line)
    executions = 0
    hard_cap = max(10, len(STAGES) * (max_revisits + 2))   # replanning can never spin forever
    while queue and executions < hard_cap:
        sid = queue.pop(0)
        if sid in done:
            continue
        executions += 1
        if sid in stage_runners:
            say(f"بنفّذ: {names[sid]}")
            stage_runners[sid](ctx)
        done.append(sid)
        failed = None
        for d in done:
            if d in checks and d not in capped:
                ok, why = checks[d](ctx)
                if not ok:
                    failed = (d, why)
                    break
        if failed:
            d, why = failed
            if revisits.get(d, 0) < max_revisits:
                revisits[d] = revisits.get(d, 0) + 1
                log.append({"stage": d, "why": why, "action": "rerun", "count": revisits[d]})
                say(f"{why} — برجع لـ {names[d]} (محاولة {revisits[d]})")
                idx = done.index(d)
                redo = done[idx:]
                done = done[:idx]
                queue = redo + [s for s in queue if s not in redo]
                continue
            log.append({"stage": d, "why": why, "action": "capped"})
            capped.add(d)
            say(f"{why} — وصلت لحد المحاولات في {names[d]}، هكمل وأنا مبيّن ده.")
        # re-plan against the NEW material: skip what turns out unneeded, add what's needed
        newp = plan_stages(ctx)
        announce_skips(newp)
        for s in newp["plan"]:
            if s not in done and s not in queue:
                say(f"ضفت {names[s]} للخطة: {'، '.join(newp['reasons'].get(s, []))}")
        queue = [s for s in HEURISTIC_ORDER if s in newp["plan"] and s not in done and s not in capped]
    if queue:
        log.append({"stage": None, "why": "وصلت للحد الأقصى لعدد الخطوات", "action": "hard_capped"})
    return ctx, log


def run_with_revisits(ctx, stage_runners, checks=None, max_revisits=2, emit=None, plan=None):
    """Run the PLAN (planner's order; defaults to plan_stages(ctx)) with the bounded
    revisit loop: after each stage, every completed stage's check re-runs against the
    new context; a failing stage is re-run (capped), every decision logged with its
    Arabic reason. stage_runners: {stage_id: fn(ctx)} mutating ctx. Returns (ctx, log)."""
    say = emit or (lambda m: None)
    checks = checks or default_checks()
    order = plan if plan is not None else plan_stages(ctx)["plan"]
    names = {s["id"]: s["name_ar"] for s in STAGES}
    log, done, revisits = [], [], {sid: 0 for sid in order}
    capped = set()   # a capped stage is noted and moves on; its check stops blocking
    i = 0
    while i < len(order):
        sid = order[i]
        if sid in stage_runners:
            say(f"بنفّذ: {names[sid]}")
            stage_runners[sid](ctx)
        if sid not in done:
            done.append(sid)
        # re-check every completed stage against the NEW context
        recheck = [d for d in done if d in checks and d not in capped]
        failed = None
        for d in recheck:
            ok, why = checks[d](ctx)
            if not ok:
                failed = (d, why)
                break
        if failed:
            d, why = failed
            if revisits.get(d, 0) < max_revisits:
                revisits[d] = revisits.get(d, 0) + 1
                log.append({"stage": d, "why": why, "action": "rerun", "count": revisits[d]})
                say(f"{why} — برجع لـ {names[d]} (محاولة {revisits[d]})")
                # drop work after the failed stage; resume from it
                done = [x for x in done if order.index(x) <= order.index(d)]
                i = order.index(d)
                continue
            log.append({"stage": d, "why": why, "action": "capped"})
            capped.add(d)
            say(f"{why} — وصلت لحد المحاولات في {names[d]}، هكمل وأنا مبيّن ده.")
        i += 1
    return ctx, log
