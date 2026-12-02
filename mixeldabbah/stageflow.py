"""Stage-ordered song pipeline with a bounded revisit loop (his 8:20 + 8:21 voice notes).
Fixed order: (1) vocal sound engineering (cleanup, autotune-to-maqam, reverb, delay, compressor),
(2) arrangement, (3) per-instrument mixing incl. rhythm, (4) final mix, (5) master.
Stages are not one-way: after each later stage, earlier stages' checks re-run against the
new context; a stage that fails its check is re-run (bounded per stage by max_revisits),
and every revisit decision is logged with its reason for the chat panel."""

STAGES = [
    {"id": "vocal_engineering", "name_ar": "هندسة صوت للصوت",
     "steps_ar": ["تنضيف", "أوتوتيون على المقام", "ريفيرب", "ديلاي", "كومبريسور"]},
    {"id": "arrangement", "name_ar": "توزيع",
     "steps_ar": ["توزيع (MIDI)"]},
    {"id": "instrument_mixing", "name_ar": "ميكس كل آلة لوحدها",
     "steps_ar": ["ميكس", "إيقاع"]},
    {"id": "final_mix", "name_ar": "ميكس نهائي",
     "steps_ar": ["ميكس"]},
    {"id": "master", "name_ar": "ماستر",
     "steps_ar": ["ماستر"]},
]


def stage_list_ar():
    """What the 'اللي هيتنفذ بالترتيب' panel shows, in his fixed order."""
    return [f"{i}. {s['name_ar']} ({'، '.join(s['steps_ar'])})" for i, s in enumerate(STAGES, 1)]


def default_checks():
    """Per-stage acceptance checks against the CURRENT context (they see later stages' output).
    Each returns (ok, reason_ar). reason_ar is used in the revisit log and the chat."""
    from . import maqam as MQ

    def vocal_ok(ctx):
        notes = ctx.get("vocal_notes") or []
        if not notes:
            return True, ""
        maqam, root = ctx.get("maqam"), ctx.get("root")
        bad = [n for n in notes if MQ.snap_to_maqam(n, maqam, root) != n]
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

    return {"vocal_engineering": vocal_ok, "arrangement": arrangement_ok,
            "instrument_mixing": instrument_mix_ok, "final_mix": final_mix_ok,
            "master": master_ok}


def run_with_revisits(ctx, stage_runners, checks=None, max_revisits=2, emit=None):
    """Run STAGES in his fixed order. After each stage, re-check every completed stage
    against the new context; re-run a failing stage (bounded), log every decision.
    stage_runners: {stage_id: fn(ctx)} performing the real work, mutating ctx.
    Returns (ctx, log)."""
    say = emit or (lambda m: None)
    checks = checks or default_checks()
    order = [s["id"] for s in STAGES]
    names = {s["id"]: s["name_ar"] for s in STAGES}
    log, completed, revisits = [], [], {sid: 0 for sid in order}
    for sid in order:
        stage_runners[sid](ctx)
        completed.append(sid)
        say(f"خلّصت مرحلة {names[sid]}.")
        for prev in list(completed):
            ok, reason = checks[prev](ctx)
            if ok:
                continue
            if revisits[prev] >= max_revisits:
                log.append({"stage": prev, "revisits": revisits[prev], "decision": "capped", "reason": reason})
                say(f"مرحلة {names[prev]} لسه محتاجة شغل بس وصلت لحد المراجعات — هكمل وأرجعلك بقرار.")
                continue
            revisits[prev] += 1
            log.append({"stage": prev, "revisits": revisits[prev], "decision": "rerun", "reason": reason})
            say(f"رجعت لمرحلة {names[prev]}: {reason}.")
            stage_runners[prev](ctx)
    return ctx, log
