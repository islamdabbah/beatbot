"""Stage 1 of his fixed workflow: vocal sound engineering.
cleanup (denoise + high-pass + loudness) -> autotune to the CONFIRMED maqam on the
24-quarter-tone grid (pitchcorrect) -> space FX (reverb + delay) -> compressor.
Maqam+tonic is a hard constraint: notes are shifted to the grid, and the report lists
every shift and every note that needed more than the safe shift limit (flagged, not hidden)."""
import os
import numpy as np


def process_vocal(audio_path, maqam, root, outdir, sr=44100, max_shift_st=2.0,
                  reverb_wet=0.16, delay_mix=0.12, emit=None):
    """Returns dict: wav (output path), notes (post-correction segment medians),
    correction (pitchcorrect report), flagged (large shifts), all_in_maqam."""
    import soundfile as sf
    import pedalboard as pb
    from . import cleanup as CL, pitchcorrect as PC
    say = emit or (lambda m: None)
    os.makedirs(outdir, exist_ok=True)
    y, in_sr = sf.read(audio_path, dtype="float32", always_2d=True)
    y = y.mean(axis=1)
    if in_sr != sr:
        import librosa
        y = librosa.resample(y, orig_sr=in_sr, target_sr=sr)
    say("بنضّف التسجيل (ضوضاء + هاي باس)…")
    y, _clean_rep = CL.cleanup(y, sr)
    say(f"بظبط النغمات على مقام {maqam}…")
    y, rep = PC.correct_to_maqam(y, sr, maqam, root, max_shift_st=max_shift_st)
    say("بحط ريفيرب وديلاي وكومبريسور…")
    board = pb.Pedalboard([
        pb.Reverb(room_size=0.28, wet_level=reverb_wet, dry_level=1.0 - reverb_wet),
        pb.Delay(delay_seconds=0.32, feedback=0.22, mix=delay_mix),
        pb.Compressor(threshold_db=-18.0, ratio=3.0, attack_ms=8.0, release_ms=120.0),
    ])
    y = board(y, sr)
    peak = float(np.max(np.abs(y))) + 1e-9
    y = y * min(1.0, 10 ** (-1 / 20) / peak)
    out = os.path.join(outdir, "vocal_engineered.wav")
    sf.write(out, y.astype(np.float32), sr)
    shifted_any = any(abs(s.get("shift_st", 0.0)) >= 0.03 for s in rep["segments"])
    if shifted_any:
        midi, hop = PC.pitch_track(y, sr)
        notes = [m for _, _, m in PC.segment_notes(midi, hop, sr)]
    else:
        notes = [s["to_midi"] for s in rep["segments"]]
    return {"wav": out, "notes": notes, "correction": rep["segments"],
            "flagged": rep["flagged_large_shifts"], "all_in_maqam": rep["all_in_maqam_after"]}
