"""End to end, zero manual placement:
 plan instruments -> match to INSTALLED plugins -> write one .mid per role named
 for its instrument + manifest.json -> render each role through its matched
 installed instrument -> mix with level balance -> master with installed effects.
Anything with no installed match is NOT faked: it is listed in `missing` with a
free recommendation. Our built-in master chain is used only if allow_builtin."""
import json, os
import numpy as np
from . import instrument_match as IM, mix_chain as MC, host_render as H, master_analyzer as M

def deliver(parts, bpm, maqam, root, style, plugins, outdir, density=0.5,
            allow_builtin=False, sr=44100, preset_dirs=(), emit=None,
            kontakt=(), samples=()):
    say = emit or (lambda m: None)
    import soundfile as sf
    from .midi_engine import parts_to_midi
    os.makedirs(outdir, exist_ok=True)
    roles_for_part = {"lead": "oriental_organ", "harmony": "strings", "chords": "piano",
                      "bass": "bass", "bass_808": "bass", "strings": "strings",
                      "rhythm": "percussion", "perc": "percussion", "perc_kit": "drums",
                      "hihat": "drums", "daff": "percussion", "stab": "synth", "qanun": "qanun", "accordion": "accordion", "pad": "strings"}
    present = [(roles_for_part.get(k, k), k) for k in parts if parts[k]]
    from .midi_engine import constrain_parts_to_maqam
    parts, _nfix = constrain_parts_to_maqam(parts, maqam, root)   # hard gate before delivery
    if _nfix:
        say(f"ظبطت {_nfix} نغمة كانت بره المقام قبل التسليم.")
    say(f"بدوّر على الآلات المنصّبة عندك لـ {len(present)} تراكات…")
    match = IM.match_instruments([(r, "") for r, _ in present], plugins)
    # unified local asset selection (spec 26f): roles no installed plugin covers
    # fall back to Kontakt libraries and loose samples already on his PC
    from . import assets as A
    # look up assets for EVERY role: a role matched only by the generic sampler
    # fallback still needs to know WHICH library/sample to load
    picks = A.match_assets([(r, "") for r, _ in present], kontakt=kontakt, samples=samples) if (kontakt or samples) else {}
    samplers = [p["name"] for p in plugins if p.get("kind") == "instrument"
                and any(k in p["name"].lower() for k in ("kontakt", "sampler", "sforzando", "halion"))]
    manifest = {"maqam": maqam, "root": root, "style": style, "bpm": bpm, "tracks": [], "missing": [], "notes": [], "asset_picks": {}}
    from . import patch_select as PS
    presets = PS.scan_presets(list(preset_dirs)) if preset_dirs else []
    rendered = []
    by_path = {p["name"]: p for p in plugins}
    from .maqam_names import part_ar as _pa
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
            manifest["missing"].append({"role": role, "why": "no installed instrument matched",
                                        "asset_pick": pick})
        elif role in ("percussion", "drums") and not by_path[plug]["kind"] == "instrument":
            manifest["missing"].append({"role": role, "why": f"{plug} is not a known instrument"})
        else:
            try:
                audio, info = H.render_midi(os.path.join(outdir, fname), by_path[plug]["path"], sr=sr,
                                         preset_path=PS.choose(role, presets, plug) if presets else None)
                tr["preset"] = info.get("preset_used")
                wav = fname.replace(".mid", ".wav"); sf.write(os.path.join(outdir, wav), audio, sr)
                tr["rendered"] = wav; rendered.append((role, audio))
            except RuntimeError as e:
                manifest["missing"].append({"role": role, "why": str(e)})
        manifest["tracks"].append(tr)
    from . import layout
    manifest["layout"] = layout.order_tracks([t["part"] for t in manifest["tracks"]])
    mix = None
    if rendered:
        n = max(len(a) for _, a in rendered)
        mix = np.zeros((n, 2), dtype=np.float32)
        for role, a in rendered:
            rms = float(np.sqrt(np.mean(a ** 2))) + 1e-9
            g = (10 ** (-24 / 20)) / rms                      # rule-based equal-loudness start
            g = min(g, 4.0)
            mix[:len(a)] += a * g
    say("بجمّع التراكات وبظبط الميكس…" if rendered else "مفيش صوت متنفّذ أخليه ميكس، هكتفي بالميدي.")
    chain = MC.build_chain(plugins)
    manifest["chain"] = chain["chain"]; manifest["recommendations"] = chain["recommendations"]
    if mix is not None:
        say("بعمل الماستر بالبلجنز اللي عندك…" if chain["chain"] else "مفيش بلجنز ماستر منصّبة، هسيب الميكس من غير ماستر وأقترح عليك.")
        import pedalboard as pb
        fx = []
        for c in chain["chain"]:
            pth = by_path[c["plugin"]]["path"]
            try:
                fx.append(pb.load_plugin(pth))
            except Exception as e:
                manifest["notes"].append(f"could not load {c['plugin']}: {str(e)[:80]}")
        if not fx and allow_builtin:
            fx = H.builtin_master_chain(); manifest["notes"].append("built-in chain used (allowed)")
        elif not fx:
            manifest["notes"].append("no installed effects: mix left unmastered (see recommendations)")
        out = pb.Pedalboard(fx)(mix.T.copy(), sr).T if fx else mix
        peak = float(np.max(np.abs(out))) + 1e-9
        out = out * min(1.0, 10 ** (-1 / 20) / peak)
        sf.write(os.path.join(outdir, "mix_master.wav"), out.astype(np.float32), sr)
        manifest["mix"] = "mix_master.wav"
        say("خلصت الميكس والماستر.")
    with open(os.path.join(outdir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    return manifest
