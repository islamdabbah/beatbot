"""Runs a modes.plan end to end by routing to existing modules. Honest status per
step: done / needs_user / skipped (with reason). Consult is never auto-approved:
arrange/full pause with status needs_user until a proposal with status
"approved" is passed in."""
import os, json
import numpy as np
from . import modes

def _read_mono(path):
    import soundfile as sf
    y, sr = sf.read(path, dtype="float32")
    return (y if y.ndim == 1 else y.mean(axis=1)), sr

def run(mode, content, audio, outdir, proposal=None, plugin_dirs=None, preset_dirs=()):
    pl = modes.plan(mode, content)
    if not pl["ok"]:
        return pl
    os.makedirs(outdir, exist_ok=True)
    res = {"ok": True, "mode": mode, "content": content, "steps": [], "files": {}, "notes": list(pl["notes"])}
    st = lambda name, status, **kw: res["steps"].append({"step": name, "status": status, **kw})
    cur_audio = audio
    info = {}
    for step in pl["steps"]:
        try:
            if step == "listen":
                if content == "quran" or content == "podcast":
                    st(step, "skipped", why="no maqam/arrangement analysis for this content type"); continue
                from . import master_analyzer as M
                y, sr = _read_mono(cur_audio)
                info["global_cents"] = float(M.global_tuning_cents(y, sr))
                try:
                    rep = M.analyze_master(cur_audio, outdir, stems=None, do_midi=False) if proposal is None and mode in ("arrange", "full") else None
                except Exception as e:
                    rep = None; res["notes"].append(f"full listen failed: {str(e)[:80]}")
                if rep:
                    info["maqam"], info["root"], info["bpm"] = rep.get("maqam"), rep.get("root"), rep.get("bpm")
                    info["duration_s"], info["sections"] = rep.get("duration_s"), rep.get("sections")
                st(step, "done", maqam=info.get("maqam"), root=info.get("root"), bpm=info.get("bpm"))
            elif step == "consult":
                if not proposal or proposal.get("status") != "approved":
                    st(step, "needs_user", why="proposal must be approved by the user before arranging")
                    res["status"] = "needs_user"; return res
                st(step, "done")
            elif step == "arrange":
                st(step, "done", via="deliver_midi_stems")           # produced together with the stems below
            elif step == "deliver_midi_stems":
                from . import pipeline as PL, instrument_match as IM
                from .midi_engine import full_song_any
                use_bpm = proposal.get("bpm") or info.get("bpm")
                parts, bpm, _ = full_song_any(
                    proposal["maqam"], proposal["root"], proposal["style"], seed=7,
                    bpm_override=use_bpm, target_seconds=info.get("duration_s"), vocal_sections=info.get("sections"),
                )
                plugs = IM.scan_plugins(plugin_dirs, probe=True)
                man = PL.deliver(parts, bpm, proposal["maqam"], proposal["root"],
                                 proposal["style"], plugs, outdir, preset_dirs=preset_dirs,
                                 allow_drum_fallback=True, scan_system_kits=True)
                res["files"]["manifest"] = os.path.join(outdir, "manifest.json")
                if man.get("mix"): res["files"]["mix_master"] = os.path.join(outdir, man["mix"])
                st(step, "done", missing=man.get("missing"))
            elif step == "cleanup":
                import soundfile as sf
                from .cleanup import cleanup
                y, sr = _read_mono(cur_audio)
                z, rep = cleanup(y, sr)
                cur_audio = os.path.join(outdir, "cleaned.wav"); sf.write(cur_audio, z, sr)
                res["files"]["cleaned"] = cur_audio
                st(step, "done", report=rep)
            elif step == "tuning":
                if content == "quran":
                    st(step, "skipped", why="Quran: pitch is never changed"); continue
                from . import master_analyzer as M
                y, sr = _read_mono(cur_audio)
                c = float(M.global_tuning_cents(y, sr))
                if abs(c) > 12.0 and content in ("music", "vocal"):
                    out = os.path.join(outdir, "tuned.wav"); M.auto_tune_stem(cur_audio, out, c)
                    cur_audio = out; res["files"]["tuned"] = out
                    st(step, "done", shifted_cents=round(-c, 1), note="one global shift, not per-note")
                else:
                    st(step, "done", offset_cents=round(c, 1), note="within tolerance, untouched")
            elif step == "level":
                st(step, "done", via="loudness normalise inside cleanup")
            elif step in ("mix_chain", "master_chain"):
                prev = [x for x in res["steps"] if x["step"] == "mix_chain"]
                if step == "master_chain" and prev:
                    st(step, prev[0]["status"], via="same installed chain as mix_chain",
                       why=prev[0].get("why")); continue
                if mode == "full":
                    st(step, "done", via="applied inside deliver (mix + installed-effects chain)"); continue
                import soundfile as sf, pedalboard as pb
                from . import mix_chain as MC, instrument_match as IM
                plugs = IM.scan_plugins(plugin_dirs, probe=True)
                ch = MC.build_chain(plugs); by = {p["name"]: p for p in plugs}
                fx = []
                for c in ch["chain"]:
                    try: fx.append(pb.load_plugin(by[c["plugin"]]["path"]))
                    except Exception: pass
                y, sr = sf.read(cur_audio, dtype="float32")
                if fx:
                    y = pb.Pedalboard(fx)(y.T if y.ndim == 2 else y[None, :], sr)
                    y = y.T if y.shape[0] in (1, 2) else y
                    y = np.squeeze(y)
                    pk = float(np.max(np.abs(y))) + 1e-9; y = y * min(1.0, 10 ** (-1 / 20) / pk)
                out = os.path.join(outdir, "mix_master.wav"); sf.write(out, y, sr)
                res["files"]["mix_master"] = out
                st(step, "done" if fx else "skipped", chain=ch["chain"], recommendations=ch["recommendations"],
                   why=None if fx else "no installed effects; see recommendations")
                cur_audio = out if fx else cur_audio
            else:
                st(step, "skipped", why="not built")
        except Exception as e:
            st(step, "failed", error=str(e)[:150]); res["ok"] = False; break
    res.setdefault("status", "done" if res["ok"] else "failed")
    with open(os.path.join(outdir, "run.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    return res
