"""End to end, zero manual placement — staged and adaptive (his 8:30 voice note):
 the stageflow planner looks at the material and decides which of the six stages are
 needed and in what order — sound repair first (noise/clipping/out-of-maqam notes, his
 8:58-8:59 notes), vocal tuning on the confirmed maqam, arrangement (MIDI + render
 through INSTALLED instruments), per-instrument mixing, final mix, master with
 installed effects — skipping what the material does not need, with a bounded revisit
 loop re-checking earlier work after every stage. Anything with no installed match is
 NOT faked: it is listed in `missing` with a free recommendation. The built-in master
 chain is used only if allow_builtin. Output is MIDI tracks + stems + manifest, never
 only a bounce."""
import json, os
import numpy as np
from . import instrument_match as IM, mix_chain as MC, host_render as H, master_analyzer as M
from . import stageflow as SF

ROLES_FOR_PART = {"lead": "oriental_organ", "harmony": "strings", "chords": "piano",
                  "bass": "bass", "bass_808": "bass", "strings": "strings",
                  "rhythm": "percussion", "perc": "percussion", "perc_kit": "drums",
                  "hihat": "drums", "daff": "percussion", "stab": "synth",
                  "qanun": "qanun", "accordion": "accordion", "pad": "strings"}


def _stats(audio):
    return {"peak": float(np.max(np.abs(audio))) if len(audio) else 0.0,
            "rms": float(np.sqrt(np.mean(audio ** 2))) + 1e-9 if len(audio) else 0.0}


def _run_repair(ctx):
    """Stage 0 (his 8:58-8:59 voice notes): repair EVERYTHING wrong in the sound —
    noise/clipping (cleanup) and out-of-tune/out-of-maqam notes (engine pitch-correction
    route; NewTone UI automation is the alternative route, untested until it runs on his
    PC) — BEFORE the maqam/autotune confirm gate and before arrangement builds on the
    vocal. Re-measures the vocal after repair so the revisit loop's checks see the
    truth, not cleared flags."""
    vocal = ctx.get("vocal_audio")
    if not vocal:
        return
    say = ctx["say"]
    import soundfile as sf
    from . import cleanup as CL, pitchcorrect as PC
    y, in_sr = sf.read(vocal, dtype="float32", always_2d=True)
    y = y.mean(axis=1)
    sr = ctx["sr"]
    if in_sr != sr:
        import librosa
        y = librosa.resample(y, orig_sr=in_sr, target_sr=sr)
    if ctx.get("vocal_noisy") or ctx.get("vocal_clipping"):
        say("بصلّح مشاكل الصوت (ضوضاء/كليبينج)…")
        y, _rep = CL.cleanup(y, sr)
        ctx["manifest"]["notes"].append("vocal repair: cleanup applied (denoise/declip)")
    if ctx.get("vocal_off_maqam"):
        from . import pitch_route as PR
        host = PR.detect_host(explicit=ctx.get("host_name"), env=os.environ)
        pl = ctx.get("plugin_names") or [p if isinstance(p, str) else (p.get("name") or "") for p in ctx.get("plugins", [])]
        route = PR.pitch_repair_route(host, PR.newtone_present(pl))
        ctx["pitch_route"] = route["route"]
        if route["message_ar"]:
            say(route["message_ar"])   # only the FL-without-NewTone case (his 9:03/9:04)
        if route["route"] == "newtone":
            ctx["manifest"]["notes"].append(
                "pitch repair: NewTone automation layer selected (UNTESTED until it runs on his PC); "
                "engine correction applied as the guaranteed baseline")
        say("بصحّح النغمات النشاز على المقام…")
        y, _rep2 = PC.correct_to_maqam(y, sr, ctx["maqam"], ctx["root"])
        ctx["manifest"]["notes"].append("pitch repair: out-of-maqam notes corrected (engine route)")
    import numpy as np, os
    out = os.path.join(ctx["outdir"], "vocal_repaired.wav")
    sf.write(out, np.asarray(y, dtype=np.float32), sr)
    ctx["vocal_audio"] = out
    midi, hop = PC.pitch_track(y, sr)
    ctx["vocal_notes"] = [m for _, _, m in PC.segment_notes(midi, hop, sr)]
    ctx["vocal_noisy"] = False
    ctx["vocal_clipping"] = False
    ctx["vocal_off_maqam"] = 0
    ctx["vocal_repaired"] = True


def _run_vocal(ctx):
    """Stage 1: cleanup + autotune to the confirmed maqam + reverb/delay/compressor."""
    import soundfile as sf
    from . import vocal_stage as VS
    say = ctx["say"]
    r = VS.process_vocal(ctx["vocal_audio"], ctx["maqam"], ctx["root"], ctx["outdir"],
                         sr=ctx["sr"], emit=say)
    ctx["vocal_wav"] = r["wav"]
    ctx["vocal_notes"] = r["notes"]
    ctx["vocal_processed"] = True
    ctx["vocal_off_maqam"] = 0
    if r["flagged"]:
        ctx["manifest"]["notes"].append(
            f"vocal: {len(r['flagged'])} notes needed shifts beyond the safe limit (flagged, still on-maqam)")
        say("في نغمات كانت بعيدة عن المقام، ظبطتها وعلّمت عليها في التقرير.")
    audio, _ = sf.read(r["wav"], dtype="float32", always_2d=True)
    # idempotent under the revisit loop: drop earlier vocal entries from prior runs,
    # otherwise the final mix sums the vocal once per run (e2e catch: 3x vocal rows)
    ctx["rendered"] = [(ro, a) for ro, a in ctx["rendered"] if ro != "vocal"]
    ctx["tracks"] = [t for t in ctx["tracks"] if t.get("part") != "vocal"]
    ctx["manifest"]["tracks"] = [t for t in ctx["manifest"]["tracks"] if t.get("part") != "vocal"]
    ctx["rendered"].insert(0, ("vocal", audio))
    ctx["tracks"].insert(0, dict(part="vocal", **_stats(audio)))
    ctx["manifest"]["tracks"].insert(0, {"part": "vocal", "role": "vocal", "midi": None,
                                         "plugin": None, "rendered": os.path.basename(r["wav"])})


def _run_arrangement(ctx):
    """Stage 2: maqam gate -> per-part MIDI named for its instrument -> render through
    the matched INSTALLED instrument (or list as missing with a recommendation)."""
    say = ctx["say"]
    import soundfile as sf
    from .midi_engine import parts_to_midi, constrain_parts_to_maqam
    from . import assets as A, patch_select as PS
    from .maqam_names import part_ar as _pa
    parts, bpm, maqam, root = ctx["song_parts"], ctx["bpm"], ctx["maqam"], ctx["root"]
    plugins, outdir, sr = ctx["plugins"], ctx["outdir"], ctx["sr"]
    manifest = ctx["manifest"]
    # idempotent under the revisit loop: a rerun replaces this stage's earlier outputs
    # instead of stacking duplicate track rows / rendered copies / missing entries
    ctx["rendered"] = [(ro, a) for ro, a in ctx["rendered"] if ro == "vocal"]
    ctx["tracks"] = [t for t in ctx["tracks"] if t.get("part") == "vocal"]
    manifest["tracks"] = [t for t in manifest["tracks"] if t.get("part") == "vocal"]
    manifest["missing"] = []
    manifest["asset_picks"] = {}
    parts, nfix = constrain_parts_to_maqam(parts, maqam, root)   # hard gate before delivery
    ctx["song_parts"] = parts
    if nfix:
        say(f"ظبطت {nfix} نغمة كانت بره المقام قبل التسليم.")
    present = [(ROLES_FOR_PART.get(k, k), k) for k in parts if parts[k]]
    say(f"بدوّر على الآلات المنصّبة عندك لـ {len(present)} تراكات…")
    match = IM.match_instruments([(r, "") for r, _ in present], plugins)
    sample_dicts = [s for s in (ctx.get("samples") or ()) if isinstance(s, dict)]
    picks = A.match_assets([(r, "") for r, _ in present],
                           kontakt=ctx["kontakt"], samples=sample_dicts) if (ctx["kontakt"] or sample_dicts) else {}
    samplers = [p["name"] for p in plugins if p.get("kind") == "instrument"
                and any(k in p["name"].lower() for k in ("kontakt", "sampler", "sforzando", "halion"))]
    presets = PS.scan_presets(list(ctx["preset_dirs"])) if ctx["preset_dirs"] else []
    by_path = {p["name"]: p for p in plugins}
    for role, part in present:
        plug = (match.get(role) or [None])[0]
        pick = None
        cands_role = picks.get(role, {}).get("candidates", [])
        if cands_role:
            pick = cands_role[0]
            manifest["asset_picks"][role] = pick
            if not plug and pick["kind"] == "kontakt" and samplers:
                plug = samplers[0]
            kws = IM.ROLE_KEYWORDS.get(role, [role])
            generic_fallback = plug and not any(k in plug.lower() + " " for k in kws)
            if pick["kind"] == "kontakt" and (generic_fallback or not plug):
                say(f"بجهّز {_pa(part)} على {plug}: ركّب مكتبة {pick['name']} (لقيتها على جهازك بالاسم)." if plug
                    else f"لقيت مكتبة كونتاكت لـ {_pa(part)} ({pick['name']}) بس مفيش كونتاكت/سامبلر منصّب يشغّلها.")
            elif not plug:
                say(f"مفيش بلجن لـ {_pa(part)}، لقيت خامة على الجهاز بالاسم: {pick['name']} (تركيب الخامات لسه مش متبني).")
        fname = f"{part}_{(plug or 'UNASSIGNED').replace(' ', '_')}.mid"
        say(f"بجهّز {_pa(part)}" + (f" على {plug}…" if plug else ": مفيش آلة منصّبة تناسبه."))
        files = parts_to_midi({part: parts[part]}, bpm=bpm, maqam=maqam, root=root)
        files[part].save(os.path.join(outdir, fname))
        tr = {"part": part, "role": role, "midi": fname, "plugin": plug, "rendered": None}
        if not plug:
            drum_audio = None
            if role in ("percussion", "drums"):
                from . import drum_render as DR
                kit = None
                if ctx.get("kit_dirs") or ctx.get("samples") or ctx.get("scan_system_kits"):
                    kit = DR.find_installed_drum_kit(
                        list(ctx.get("kit_dirs") or ()) + list(ctx.get("samples") or ()),
                        scan_defaults=bool(ctx.get("scan_system_kits")),
                    )
                if kit or ctx.get("allow_drum_fallback"):
                    try:
                        drum_audio, dinfo = DR.render_drum_midi(
                            os.path.join(outdir, fname), sr=sr, kit=kit,
                            allow_builtin_fallback=bool(ctx.get("allow_drum_fallback")),
                        )
                        wav = fname.replace(".mid", ".wav")
                        sf.write(os.path.join(outdir, wav), drum_audio, sr)
                        tr["rendered"] = wav
                        tr["drum_source"] = dinfo["source"]
                        tr["kit"] = dinfo["kit"]
                        ctx["rendered"].append((role, drum_audio))
                        ctx["tracks"].append(dict(part=part, **_stats(drum_audio)))
                        if dinfo["source"].startswith("builtin"):
                            manifest["notes"].append(f"{part}: {dinfo['kit']} (no drum VST3/kit installed)")
                        else:
                            manifest["notes"].append(f"{part}: rendered via installed kit '{dinfo['kit']}'")
                    except Exception as e:
                        manifest["missing"].append({"role": role, "why": str(e), "asset_pick": pick})
            if drum_audio is None:
                manifest["missing"].append({"role": role, "why": "no installed instrument matched",
                                            "asset_pick": pick})
        elif role in ("percussion", "drums") and not by_path[plug]["kind"] == "instrument":
            manifest["missing"].append({"role": role, "why": f"{plug} is not a known instrument"})
        else:
            try:
                audio, info = H.render_midi(os.path.join(outdir, fname), by_path[plug]["path"], sr=sr,
                                            preset_path=PS.choose(role, presets, plug) if presets else None)
                tr["preset"] = info.get("preset_used")
                wav = fname.replace(".mid", ".wav")
                sf.write(os.path.join(outdir, wav), audio, sr)
                tr["rendered"] = wav
                ctx["rendered"].append((role, audio))
                ctx["tracks"].append(dict(part=part, **_stats(audio)))
            except RuntimeError as e:
                manifest["missing"].append({"role": role, "why": str(e)})
        manifest["tracks"].append(tr)
    ctx["parts"] = ctx["song_parts"]     # arrangement check reads this
    if not ctx["rendered"]:
        say("مفيش صوت متنفّذ أخليه ميكس، هكتفي بالميدي.")


def _equal_loudness_gains(ctx):
    gains = {}
    for (role, audio) in ctx["rendered"]:
        rms = float(np.sqrt(np.mean(audio ** 2))) + 1e-9
        gains[role] = min((10 ** (-24 / 20)) / rms, 4.0)   # rule-based equal-loudness start
    return gains


def _run_instr_mix(ctx):
    """Stage 3: each instrument (and rhythm) gets its own level treatment."""
    ctx["say"]("بظبط مستوى كل آلة لوحدها…")
    ctx["gains"] = _equal_loudness_gains(ctx)
    for t in ctx["tracks"]:                      # post-gain stats for the revisit checks
        g = ctx["gains"].get(_role_of(ctx, t["part"]), 1.0)
        t["peak"] *= g
        t["rms"] *= g


def _role_of(ctx, part):
    for role, p in [(ROLES_FOR_PART.get(k, k), k) for k in ctx["song_parts"]]:
        if p == part:
            return role
    return "vocal" if part == "vocal" else part


def _run_final_mix(ctx):
    """Stage 4: sum everything with the per-instrument gains into one mix."""
    ctx["say"]("بجمّع التراكات وبظبط الميكس…")
    gains = ctx.get("gains") or _equal_loudness_gains(ctx)
    ctx["gains"] = gains
    rendered = ctx["rendered"]
    n = max(len(a) for _, a in rendered)
    mix = np.zeros((n, 2), dtype=np.float32)
    for role, a in rendered:
        mix[:len(a)] += a * gains.get(role, 1.0)
    peak = float(np.max(np.abs(mix))) + 1e-9
    if peak > 10 ** (-1 / 20):
        mix = mix * (10 ** (-1 / 20) / peak)
        ctx["manifest"]["notes"].append("final mix normalized to -1 dBFS peak")
    ctx["mix"] = mix
    ctx["mix_peak"] = float(np.max(np.abs(mix)))
    ctx["mix_wav"] = "mix"


def _run_master(ctx):
    """Stage 5: master through his INSTALLED effects (or built-in only if allowed),
    then verify loudness and bring it into -16..-8 LUFS without crossing the peak ceiling."""
    say = ctx["say"]
    import soundfile as sf
    import pedalboard as pb
    plugins, outdir, sr = ctx["plugins"], ctx["outdir"], ctx["sr"]
    manifest = ctx["manifest"]
    by_path = {p["name"]: p for p in plugins}
    chain = MC.build_chain(plugins)
    manifest["chain"] = chain["chain"]
    manifest["recommendations"] = chain["recommendations"]
    say("بعمل الماستر بالبلجنز اللي عندك…" if chain["chain"]
        else "مفيش بلجنز ماستر منصّبة، هسيب الميكس من غير ماستر وأقترح عليك.")
    fx = []
    for c in chain["chain"]:
        try:
            fx.append(pb.load_plugin(by_path[c["plugin"]]["path"]))
        except Exception as e:
            manifest["notes"].append(f"could not load {c['plugin']}: {str(e)[:80]}")
    if not fx and ctx["allow_builtin"]:
        fx = H.builtin_master_chain()
        manifest["notes"].append("built-in chain used (allowed)")
    elif not fx:
        manifest["notes"].append("no installed effects: mix left unmastered (see recommendations)")
    out = pb.Pedalboard(fx)(ctx["mix"].T.copy(), sr).T if fx else ctx["mix"]
    peak = float(np.max(np.abs(out))) + 1e-9
    out = out * min(1.0, 10 ** (-1 / 20) / peak)
    try:
        import pyloudnorm as pyln
        lufs = float(pyln.Meter(sr).integrated_loudness(out))
        if np.isfinite(lufs) and not (-16.0 <= lufs <= -8.0):
            target = min(max(lufs, -16.0), -8.0)
            g = 10 ** ((target - lufs) / 20)
            ceiling = 10 ** (-1 / 20) / (float(np.max(np.abs(out))) * g + 1e-9)
            out = out * g * min(1.0, ceiling)
            lufs = float(pyln.Meter(sr).integrated_loudness(out))
            manifest["notes"].append(f"master loudness adjusted toward -16..-8 LUFS (now {lufs:.1f})")
        ctx["master_lufs"] = lufs
    except Exception as e:
        manifest["notes"].append(f"loudness check skipped: {str(e)[:60]}")
    sf.write(os.path.join(outdir, "mix_master.wav"), out.astype(np.float32), sr)
    manifest["mix"] = "mix_master.wav"
    ctx["mastered"] = True
    say("خلصت الميكس والماستر.")


def deliver(parts, bpm, maqam, root, style, plugins, outdir, density=0.5,
            allow_builtin=False, sr=44100, preset_dirs=(), emit=None,
            kontakt=(), samples=(), vocal_audio=None, max_revisits=2,
            allow_drum_fallback=False, scan_system_kits=False, bpm_source=None, kit_dirs=()):
    """Plan -> run the needed stages adaptively -> manifest. Same outputs as before,
    plus manifest['plan'] (the planner's Arabic plan, what the panel shows) and
    manifest['revisit_log'] (what was re-checked and why)."""
    say = emit or (lambda m: None)
    os.makedirs(outdir, exist_ok=True)
    ctx = {"song_parts": parts, "bpm": bpm, "maqam": maqam, "root": root, "style": style,
           "plugins": plugins, "outdir": outdir, "sr": sr, "preset_dirs": preset_dirs,
           "kontakt": kontakt, "samples": samples, "kit_dirs": kit_dirs, "allow_builtin": allow_builtin,
           "allow_drum_fallback": allow_drum_fallback, "scan_system_kits": scan_system_kits,
           "say": say, "rendered": [], "tracks": [],
           "manifest": {"maqam": maqam, "root": root, "style": style, "bpm": bpm,
                        "bpm_source": bpm_source or "request",
                        "tracks": [], "missing": [], "notes": [], "asset_picks": {}}}
    if vocal_audio:
        ctx["vocal_audio"] = vocal_audio
    runners = {"sound_repair": _run_repair, "vocal_engineering": _run_vocal, "arrangement": _run_arrangement,
               "instrument_mixing": _run_instr_mix, "final_mix": _run_final_mix,
               "master": _run_master}
    plan0 = SF.plan_stages(ctx)
    ctx["manifest"]["plan"] = SF.plan_list_ar(plan0)
    ctx, log = SF.run_adaptive(ctx, runners, max_revisits=max_revisits, emit=emit)
    manifest = ctx["manifest"]
    manifest["revisit_log"] = log
    from . import layout
    manifest["layout"] = layout.order_tracks([t["part"] for t in manifest["tracks"]])
    with open(os.path.join(outdir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    return manifest
