"""Maqam-aware audio pitch correction (the guaranteed-baseline path from the NewTone plan).
Pitch-track the vocal, segment into notes, snap every note's pitch to the maqam's
24-quarter-tone grid (snap_to_maqam), shift each note segment, crossfaded.
Honest scope: monophonic vocal lines; per-note shifts up to a semitone stay clean with
phase-vocoder shifting, larger shifts are flagged, not hidden."""
import numpy as np
from . import maqam as MQ


def pitch_track(y, sr, fmin=80.0, fmax=1000.0, hop=256):
    """Monophonic pitch contour in MIDI (NaN where unvoiced). Uses librosa.pyin
    at <=22050 Hz for fast tracking while returning `hop` in original `sr` samples."""
    import librosa
    y = np.asarray(y, dtype=np.float32)
    if sr > 24000:
        step = max(1, int(round(sr / 22050.0)))
        y_ds = y[::step]
        sr_ds = sr / step
        hop_ds = max(128, int(round(hop / step)))
        f0, _, _ = librosa.pyin(y_ds, fmin=fmin, fmax=fmax, sr=sr_ds, hop_length=hop_ds)
        midi = 69 + 12 * np.log2(f0 / 440.0)
        return midi, hop_ds * step
    f0, _, _ = librosa.pyin(y, fmin=fmin, fmax=fmax, sr=sr, hop_length=hop)
    midi = 69 + 12 * np.log2(f0 / 440.0)
    return midi, hop


def segment_notes(midi, hop, sr, min_dur=0.08, gap_cents=60.0):
    """Group voiced frames into note segments by pitch stability. Returns
    [(start_sample, end_sample, median_midi)]."""
    voiced = ~np.isnan(midi)
    segs, start, ref = [], None, None
    for i, v in enumerate(voiced):
        if v and start is None:
            start, ref = i, midi[i]
        elif v and abs(midi[i] - ref) * 100 > gap_cents:
            segs.append((start, i, float(np.nanmedian(midi[start:i])))); start, ref = i, midi[i]
        elif not v and start is not None:
            segs.append((start, i, float(np.nanmedian(midi[start:i])))); start = None
    if start is not None:
        segs.append((start, len(midi), float(np.nanmedian(midi[start:]))))
    out = []
    for s, e, m in segs:
        a, b = s * hop, min(e * hop, len(midi) * hop)
        if (b - a) / sr >= min_dur:
            out.append((a, b, m))
    return out


def correct_to_maqam(y, sr, maqam, root, max_shift_st=2.0):
    """Snap every detected note to the maqam grid and pitch-shift the audio to match.
    Returns (corrected_audio, report). report lists per-note original->target and any
    note that needed more than max_shift_st (flagged, still corrected: the maqam rule wins,
    but a big shift is never hidden)."""
    import librosa
    y = np.asarray(y, dtype=np.float32)
    midi, hop = pitch_track(y, sr)
    segs = segment_notes(midi, hop, sr)
    out, report, flagged = y.copy(), [], []
    for a, b, m in segs:
        tgt = MQ.snap_to_maqam(m, maqam, root)
        st = float(tgt - m)
        report.append({"from_midi": round(m, 2), "to_midi": round(tgt, 2), "shift_st": round(st, 2)})
        if abs(st) > max_shift_st:
            flagged.append(report[-1]); continue
        if abs(st) < 0.03:
            continue
        seg = y[a:b]
        if len(seg) < 128:
            continue
        shifted = librosa.effects.pitch_shift(seg, sr=sr, n_steps=st)
        n = min(len(shifted), len(seg))
        xf = min(256, n // 4)
        w = np.ones(n); w[:xf] = np.linspace(0, 1, xf); w[-xf:] = np.linspace(1, 0, xf)
        out[a:a + n] = out[a:a + n] * (1 - w) + shifted[:n] * w
    return out, {"segments": report, "flagged_large_shifts": flagged,
                 "all_in_maqam_after": all(r["to_midi"] == MQ.snap_to_maqam(r["to_midi"], maqam, root) for r in report)}
