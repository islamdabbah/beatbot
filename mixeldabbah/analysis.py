"""Maqam analysis: detect the maqam from a set of played MIDI pitches.
Pitch-class histogram (24-bin, quarter-tone resolution) matched against
maqam templates. Tested: detects kurd/hijaz/bayati/rast from generated sets.
"""
from .maqam import MAQAMAT, ARABIC_MAQAMAT, NOTE_NAMES, AR_NOTE

def _pc24(pitch):
    """Pitch -> quarter-tone pitch class 0..23 (0=C, 1=C+50c, 2=C#, ...)."""
    pc = pitch % 12
    return int(round(pc * 2)) % 24

def detect_maqam(pitches, top=3, arabic_only=False):
    """pitches: list of MIDI pitches (floats ok, .5 = quarter sharp).
    Returns [(maqam, root_pc, score), ...] best first."""
    hist = [0.0] * 24
    for p in pitches:
        hist[_pc24(p)] += 1.0
    total = sum(hist) or 1.0
    hist = [h / total for h in hist]
    catalog = ARABIC_MAQAMAT if arabic_only else MAQAMAT
    results = []
    for name, ivs in catalog.items():
        for root in range(12):
            # template in 24-bin space
            tmpl = [0.0] * 24
            for iv in ivs:
                tmpl[(int(round(iv * 2)) + root * 2) % 24] = 1.0
            # score: covered played mass minus penalty for played out-of-scale
            in_scale = sum(hist[i] for i in range(24) if tmpl[i])
            out_scale = sum(hist[i] for i in range(24) if not tmpl[i])
            score = in_scale - 1.6 * out_scale + 0.5 * hist[(root * 2) % 24]  # tonic emphasis
            results.append((name, root, round(score, 3)))
    results.sort(key=lambda r: -r[2])
    # dedupe same maqam different roots
    seen, out = set(), []
    for name, root, score in results:
        if name in seen:
            continue
        seen.add(name)
        out.append((name, NOTE_NAMES[root], score))
        if len(out) == top:
            break
    return out

def note_label(pitch):
    """Human label for a pitch, e.g. 'E half-flat (مي نص بيمول)'."""
    base = int(pitch) % 12
    quarter = (pitch % 1) != 0
    nm = NOTE_NAMES[base]
    ar = AR_NOTE[nm]
    if quarter:
        return f"{nm}+50c ({ar} نص بيمول)"
    return f"{nm} ({ar})"
