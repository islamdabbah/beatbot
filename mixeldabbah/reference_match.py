"""Reference matching: 'make it like song X'.
fetch_reference(): yt-dlp download -> LOCAL feature (needs Islam's PC/internet;
YouTube's bot check blocks it from our cloud sandbox, so the fetch itself is
NOT tested here).
profile_audio(): tempo, maqam, band balance and per-stem loudness of any audio.
Tested here on local files. match_plan(): differences between a track and a
reference as concrete mix/arrangement moves."""
import os, subprocess
import numpy as np
from . import master_analyzer as M

def fetch_reference(query_or_url, outdir):
    os.makedirs(outdir, exist_ok=True)
    tmpl = os.path.join(outdir, "reference.%(ext)s")
    target = query_or_url if query_or_url.startswith("http") else f"ytsearch1:{query_or_url}"
    r = subprocess.run(["yt-dlp", "-x", "--audio-format", "wav", "-o", tmpl, target],
                       capture_output=True, text=True)
    p = os.path.join(outdir, "reference.wav")
    if r.returncode != 0 or not os.path.exists(p):
        raise RuntimeError("yt-dlp failed: " + (r.stderr or "")[-200:])
    return p

def profile_audio(path, stems=None):
    import librosa
    y, sr = M._load(path)
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    tempo = float(np.atleast_1d(tempo)[0])
    be, _ = M.range_gaps(path)
    prof = {"bpm": round(tempo, 1), "bands": {k: round(v, 4) for k, v in be.items()},
            "rms_db": round(20 * np.log10(float(np.sqrt(np.mean(y ** 2))) + 1e-9), 1)}
    notes = [m for m, n in M._segment_notes(M._hz_to_midi(M.track_pitch(y, sr)))]
    det = M.detect_maqam_from_notes(notes)
    prof["maqam"] = det[0][:2] if det else None
    if stems:
        prof["stem_db"] = {k: v["current_db"] for k, v in M.level_advice(stems, 0).items()}
    return prof

def match_plan(mine, ref, tol=0.35):
    """Concrete moves to move `mine` toward `ref` (all profile_audio() dicts)."""
    moves = []
    if abs(mine["bpm"] - ref["bpm"]) > 3:
        moves.append(f"tempo: {mine['bpm']} -> {ref['bpm']} BPM")
    for b, rv in ref["bands"].items():
        mv = mine["bands"].get(b, 0)
        if rv > 0 and abs(mv - rv) / rv > tol and abs(mv - rv) > 0.01:
            moves.append(f"{b}: {'raise' if mv < rv else 'lower'} (yours {mv:.3f}, ref {rv:.3f} of energy)")
    d = ref["rms_db"] - mine["rms_db"]
    if abs(d) > 2:
        moves.append(f"overall level: {'+' if d > 0 else ''}{d:.1f} dB")
    return moves


def arrange_like(my_profile, ref_profile, style_id, seed=5):
    """Arrangement shaped by the reference (tempo, density) but keyed ONLY to the
    maqam detected from the user's own track. The reference's maqam is never read.
    Returns (parts, bpm, used_maqam, root)."""
    from .midi_engine import full_song_any
    if not my_profile.get("maqam"):
        raise RuntimeError("no maqam detected on the user's own track; cannot arrange")
    maqam, root = my_profile["maqam"][0], my_profile["maqam"][1]
    parts, bpm, _ = full_song_any(maqam, root, style_id, seed=seed)
    target = ref_profile.get("bpm") or bpm
    scale = 1.0
    # density: thin the lead/harmony events when the reference is sparser
    dens = ref_profile.get("density")
    if dens is not None and dens < 0.7:
        for k in ("harmony", "strings", "chords"):
            if k in parts:
                parts[k] = parts[k][::2]
    return parts, int(target) if 50 <= target <= 200 else bpm, maqam, root

def parts_in_maqam(parts, maqam, root, skip=("rhythm", "perc", "perc_kit", "drums", "perc_drum", "hihat", "daff")):
    """True if every pitched note belongs to the maqam (quarter-tone aware)."""
    pcs = set(M.maqam_pcs24(maqam, root))
    bad = []
    for name, evs in parts.items():
        if name in skip:
            continue
        for p, v, d, t in evs:
            if int(round((p % 12) * 2)) % 24 not in pcs:
                bad.append((name, p))
    return not bad, bad[:5]
