"""Local samples library (spec section 26). LOCAL-ONLY: scans folders already on
his computer, never downloads anything. Indexes every audio file with an honest
per-sample analysis so arrangement can later pull fitting ones.

Per sample: duration, estimated tempo (loops only), maqam/key candidates
(melodic only, same estimator as analysis.py - quarter-tone aware), and a type
guess: one-shot / loop / long. Percussive vs melodic via harmonic-percussive
separation. All values are ESTIMATES; nothing is guaranteed without him listening.
Type guesses like "sajat" are NOT attempted - we cannot reliably name a sample's
instrument; we only mark percussive one-shots vs melodic ones.
"""
import os, json, hashlib
import numpy as np

AUDIO_EXT = {".wav", ".mp3", ".flac", ".aiff", ".aif", ".ogg", ".m4a"}
ONESHOT_MAX_S = 1.5     # shorter than this: one-shot hit
LOOP_MAX_S = 16.0       # longer than this: not a loop
PERC_ONSET_MIN = 2.0    # onsets/sec above which a loop is "percussive" (estimate)


def _classify(dur_s, onset_rate, melodic_ratio):
    if dur_s <= ONESHOT_MAX_S:
        return "one-shot percussive" if melodic_ratio < 0.5 else "one-shot melodic"
    if dur_s <= LOOP_MAX_S:
        return "loop percussive" if melodic_ratio < 0.5 else "loop melodic"
    return "long"


def analyze_sample(path, sr=22050):
    """-> dict with duration, type guess, optional bpm and maqam candidates.
    Never throws: unreadable files come back with error set (honest, not skipped silently)."""
    import librosa
    from .analysis import detect_maqam
    out = {"path": path, "error": None}
    try:
        y, sr = librosa.load(path, sr=sr, mono=True)
    except Exception as e:
        out["error"] = f"unreadable: {type(e).__name__}"
        return out
    dur = float(len(y) / sr)
    out["duration_s"] = round(dur, 2)
    if dur < 0.05:
        out["error"] = "empty"
        return out
    y_h, y_p = librosa.effects.hpss(y)
    e_h = float(np.sum(y_h ** 2)); e_p = float(np.sum(y_p ** 2))
    melodic_ratio = e_h / (e_h + e_p + 1e-12)
    onsets = librosa.onset.onset_detect(y=y_p, sr=sr, units="time")
    onset_rate = len(onsets) / dur
    out["type"] = _classify(dur, onset_rate, melodic_ratio)
    out["bpm"] = None
    out["maqam"] = []
    if "loop" in out["type"] or dur > LOOP_MAX_S:
        try:
            tempo = librosa.beat.beat_track(y=y_p, sr=sr)[0]
            out["bpm"] = round(float(np.atleast_1d(tempo)[0]))
        except Exception:
            pass
    if melodic_ratio >= 0.5 and dur > 0.3:
        try:
            f0 = librosa.pyin(y_h, fmin=80, fmax=800, sr=sr)[0]
            f0 = f0[~np.isnan(f0)]
            if len(f0) > 8:
                pitches = 69 + 12 * np.log2(f0 / 440.0)
                out["maqam"] = detect_maqam(pitches, top=3)
        except Exception:
            pass
    return out


def scan_library(roots, index_path=None, progress=None):
    """Walk roots, analyze every audio file. Returns {"samples": [...], "errors": n}.
    progress(n_done, n_total, path) called per file if given (narration hook).
    index_path: write the JSON index there (UTF-8, absolute paths kept as found)."""
    files = []
    for root in roots:
        for dirpath, _dirs, names in os.walk(root):
            for fn in names:
                if os.path.splitext(fn)[1].lower() in AUDIO_EXT:
                    files.append(os.path.join(dirpath, fn))
    files.sort()
    samples = []
    errs = 0
    for i, f in enumerate(files, 1):
        if progress:
            progress(i, len(files), f)
        s = analyze_sample(f)
        s["id"] = hashlib.sha1(f.encode("utf-8")).hexdigest()[:12]
        if s["error"]:
            errs += 1
        samples.append(s)
    lib = {"version": 1, "roots": list(roots), "count": len(samples),
           "unreadable": errs, "samples": samples}
    if index_path:
        with open(index_path, "w", encoding="utf-8") as fh:
            json.dump(lib, fh, ensure_ascii=False, indent=1)
    return lib
