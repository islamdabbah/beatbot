"""Ensemble analysis: several engines vote on maqam/key so the result is stronger
than any single one. Voters:
  1. Template matching on MIDI pitch classes (analysis.detect_maqam)
  2. librosa chroma from audio -> same maqam templates
  3. Krumhansl-Schmuckler key profiles (western major/minor) via numpy
Each voter returns scored candidates; we merge by weighted vote.
"""
import numpy as np
from .maqam import MAQAMAT, ARABIC_MAQAMAT, NOTE_NAMES, is_arabic_maqam
from .analysis import _pc24, detect_maqam

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

def _coverage(chroma, pcs, root):
    total = chroma.sum()
    if total == 0: return 0.0
    inside = sum(chroma[p] for p in pcs)
    tonic_bonus = 0.1 * chroma[root] / total
    return inside / total + tonic_bonus

def _templates_12(arabic_only=True):
    """Fold each maqam's 24-EDO intervals to 12-TET pitch-class sets (quarter tones snap down)."""
    out = {}
    catalog = ARABIC_MAQAMAT if arabic_only else MAQAMAT
    for name, pcs in catalog.items():
        out[name] = {int(round(p)) % 12 for p in pcs}
    return out

_T12_ALL = _templates_12(arabic_only=False)
_T12_AR = _templates_12(arabic_only=True)

def _score_pcset(chroma, pcs):
    sub = chroma[list(pcs)]
    return float(sub.sum() / (chroma.sum() + 1e-9))

_PRIMARY_MAQAMAT = {"rast", "bayati", "hijaz", "kurd", "nahawand", "saba", "ajam", "sikah", "nikriz"}

def voter_templates_12(chroma, top=5, arabic_only=True):
    res = []
    t12 = _T12_AR if arabic_only else _T12_ALL
    catalog = ARABIC_MAQAMAT if arabic_only else MAQAMAT
    for name, pcs in t12.items():
        has_q = any((iv % 1) != 0 for iv in catalog[name])
        best_r, best = 0, 0
        for r in range(12):
            s = _coverage(chroma, {(p + r) % 12 for p in pcs}, r)
            if s > best: best, best_r = s, r
        # 12-TET chroma cannot see quarter tones: break exact 12-TET ties in favour of 12-TET scales
        score = best - (0.005 if has_q else 0.0)
        res.append((score, name, NOTE_NAMES[best_r]))
    res.sort(key=lambda x: (-x[0], x[1] not in _PRIMARY_MAQAMAT, x[1]))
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

def ensemble(path, top=5, arabic_only=True):
    """Analyze a WAV/MP3/MID file with all voters and merge their votes.
    When arabic_only=True, Western-only labels (ionian/aeolian) are never accepted as
    Arabic maqam results and ties / low confidence are honestly flagged."""
    ext = path.lower().rsplit(".", 1)[-1]
    if ext in ("mid", "midi"):
        chroma = chroma_from_midi(path)
        source = "midi"
    else:
        chroma = chroma_from_audio(path)
        source = "audio"
    votes = {}
    per_voter = {}
    tpl = voter_templates_12(chroma, top, arabic_only=arabic_only)
    krum = voter_krumhansl(chroma, 3)
    per_voter["maqam_templates"] = [(n, r, round(s, 3)) for s, n, r in tpl]
    per_voter["krumhansl"] = [(n, r, round(s, 3)) for s, n, r in krum]
    for rank, (s, name, root) in enumerate(tpl):
        key = (name, root)
        votes[key] = votes.get(key, 0.0) + 2.0 * s * (top - rank)
    if not arabic_only:
        for rank, (s, name, root) in enumerate(krum):
            key = (name, root)
            votes[key] = votes.get(key, 0.0) + 1.0 * s * (top - rank)
    merged = sorted(votes.items(), key=lambda kv: -kv[1])
    top_list = [(n, r, round(v, 2)) for (n, r), v in merged[:top]]
    # Real agreement: top maqam template root matches Krumhansl root (or top template score >= 0.7)
    # AND no narrow tie between distinct pitch-class sets
    tpl_top = tpl[0] if tpl else None
    krum_top = krum[0] if krum else None
    tied = False
    if len(tpl) >= 2:
        k0 = (tpl[0][2], tuple(MAQAMAT[tpl[0][1]]))
        for s2, n2, r2 in tpl[1:]:
            if (r2, tuple(MAQAMAT[n2])) != k0:
                if abs(tpl[0][0] - s2) < 0.025:
                    tied = True
                break
    low_conf = not tpl_top or tpl_top[0] < 0.55
    root_agree = bool(tpl_top and krum_top and tpl_top[2] == krum_top[2])
    refused = bool(arabic_only and (low_conf or (tied and not root_agree)))
    return {
        "source": source,
        "top": top_list,
        "voters": per_voter,
        "agree": bool(tpl_top and root_agree and not tied and not low_conf),
        "tied": tied,
        "confidence": "low" if (low_conf or tied) else ("high" if root_agree and tpl_top[0] >= 0.75 else "medium"),
        "refused": refused,
        "reason_ar": ("النتيجة مش مؤكدة أو فيها تعادل بين مقامات، يفضّل تأكيد المقام بنفسك." if refused else None),
    }
