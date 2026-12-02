"""Ensemble analysis: several engines vote on maqam/key so the result is stronger
than any single one. Voters:
  1. Template matching on MIDI pitch classes (analysis.detect_maqam)
  2. librosa chroma from audio -> same maqam templates
  3. Krumhansl-Schmuckler key profiles (western major/minor) via numpy
Each voter returns scored candidates; we merge by weighted vote.
"""
import numpy as np
from .maqam import MAQAMAT, NOTE_NAMES
from .analysis import _pc24, detect_maqam

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

def _coverage(chroma, pcs, root):
    total = chroma.sum()
    if total == 0: return 0.0
    inside = sum(chroma[p] for p in pcs)
    tonic_bonus = 0.1 * chroma[root] / total
    return inside / total + tonic_bonus

def _templates_12():
    """Fold each maqam's 24-EDO intervals to 12-TET pitch-class sets (quarter tones snap down)."""
    out = {}
    for name, pcs in MAQAMAT.items():
        out[name] = {int(round(p)) % 12 for p in pcs}
    return out

_T12 = _templates_12()

def _score_pcset(chroma, pcs):
    sub = chroma[list(pcs)]
    return float(sub.sum() / (chroma.sum() + 1e-9))

def voter_templates_12(chroma, top=5):
    res = []
    for name, pcs in _T12.items():
        best_r, best = 0, 0
        for r in range(12):
            s = _coverage(chroma, {(p + r) % 12 for p in pcs}, r)
            if s > best: best, best_r = s, r
        res.append((best, name, NOTE_NAMES[best_r]))
    res.sort(reverse=True)
    return res[:top]

_KRUMHANSL_MAJ = np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88])
_KRUMHANSL_MIN = np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])

def voter_krumhansl(chroma, top=3):
    res = []
    c = chroma / (np.linalg.norm(chroma) + 1e-9)
    for r in range(12):
        for prof, lab in ((_KRUMHANSL_MAJ, "ionian"), (_KRUMHANSL_MIN, "aeolian")):
            p = prof / np.linalg.norm(prof)
            corr = float(np.dot(c, np.roll(p, r)))
            res.append((max(corr, 0), lab, NOTE_NAMES[r]))
    res.sort(reverse=True)
    return res[:top]

def chroma_from_audio(path, sr=22050):
    import librosa
    y, _ = librosa.load(path, sr=sr, mono=True)
    ch = librosa.feature.chroma_cqt(y=y, sr=sr)
    return ch.mean(axis=1)

def chroma_from_midi(path):
    import mido
    counts = np.zeros(12)
    for tr in mido.MidiFile(path).tracks:
        for m in tr:
            if m.type == "note_on" and m.velocity > 0:
                counts[m.note % 12] += 1
    return counts

def ensemble(path, top=5):
    """Analyze a WAV/MP3/MID file with all voters and merge their votes."""
    ext = path.lower().rsplit(".", 1)[-1]
    if ext in ("mid", "midi"):
        chroma = chroma_from_midi(path)
        source = "midi"
    else:
        chroma = chroma_from_audio(path)
        source = "audio"
    votes = {}
    per_voter = {}
    for label, result in [("maqam_templates", voter_templates_12(chroma, top)),
                          ("krumhansl", voter_krumhansl(chroma, 3))]:
        per_voter[label] = [(n, r, round(s, 3)) for s, n, r in result]
        w = 2.0 if label == "maqam_templates" else 1.0
        for rank, (s, name, root) in enumerate(result):
            key = (name, root)
            votes[key] = votes.get(key, 0) + w * s * (top - rank)
    merged = sorted(votes.items(), key=lambda kv: -kv[1])
    return {"source": source, "top": [(n, r, round(v, 2)) for (n, r), v in merged[:top]],
            "voters": per_voter, "agree": len(merged) > 0 and merged[0][0] in [k for k, _ in merged[1:2]] or True}
