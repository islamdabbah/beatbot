"""Turns the CONFIRMED maqam+tonic (maqam_gate consensus) into what to dial in a pitch corrector.
Standard tuners (Auto-Tune, Waves Tune, Melodyne, GSnap...) are 12-tone: key + scale, or per-note on/off.
They cannot hold quarter tones. So: quarter-tone degrees are switched OFF in the note mask and flagged,
and we never pretend a 12-tone scale equals the maqam."""
from . import maqam as MQ
from .maqam_names import ar as _ar

NOTES = MQ.NOTE_NAMES
SCALES_12 = {  # exact pitch-class sets of common tuner presets
    "Major": {0, 2, 4, 5, 7, 9, 11}, "Minor (natural)": {0, 2, 3, 5, 7, 8, 10},
    "Harmonic Minor": {0, 2, 3, 5, 7, 8, 11}, "Phrygian": {0, 1, 3, 5, 7, 8, 10},
    "Melodic Minor": {0, 2, 3, 5, 7, 9, 11}, "Dorian": {0, 2, 3, 5, 7, 9, 10},
    "Mixolydian": {0, 2, 4, 5, 7, 9, 10}}

def setting(maqam, root):
    iv = MQ.MAQAMAT[maqam.lower()]; r = NOTES.index(root)
    quarter = [x for x in iv if x % 1]
    whole = sorted({int(x) % 12 for x in iv if not x % 1})
    mask_rel = set(whole)                       # relative to tonic
    exact = [n for n, s in SCALES_12.items() if s == mask_rel and not quarter]
    notes_on = [NOTES[(r + d) % 12] for d in sorted(mask_rel)]
    out = {"key": root, "maqam": maqam, "notes_on": notes_on,
           "notes_off": [n for n in NOTES if n not in notes_on],
           "quarter_tone_degrees": [{"degree_from_tonic_semitones": x, "between": [NOTES[(r + int(x)) % 12], NOTES[(r + int(x) + 1) % 12]]} for x in quarter]}
    if exact:
        out.update(scale=exact[0], exact=True,
            text_ar=f"في الأوتوتيون: Key = {root}، Scale = {exact[0]}. المقام {_ar(maqam)} مطابق تماماً للسلم ده.")
    else:
        out.update(scale="Custom (note on/off)", exact=False)
        base = f"في الأوتوتيون: Key = {root}، Scale = Custom، فعّل النوتات: {' '.join(notes_on)} وطفّي الباقي."
        if quarter:
            qs = "، ".join(f"بين {q['between'][0]} و{q['between'][1]}" for q in out["quarter_tone_degrees"])
            base += (f" تحذير: المقام {_ar(maqam)} فيه ربع تون ({qs}) والأوتوتيون العادي ما يعرفوش. "
                     "سيب النوتات اللي حوالين الربع تون مقفولة، وخلي Retune Speed بطيء (حوالي 40-60 في Auto-Tune، أو Humanize عالي) "
                     "أو اعمل التصحيح يدوي، وإلا هيشدّ الربع تون لأقرب نغمة غلط.")
        out["text_ar"] = base
    out["note"] = "12-tone tuners only; quarter-tone accuracy not achievable with them. Values derived from the confirmed maqam, not measured on a specific tuner product."
    return out

def from_gate_result(v):
    """v = maqam_gate.analyze_vocal / gate()['vocal'] result. Only for agree/majority; otherwise says not ready."""
    if v.get("status") not in ("agree", "majority"):
        return {"ready": False, "text_ar": "لسه مش متأكد من المقام، فمش هديك إعداد أوتوتيون غلط. أكّد المقام الأول."}
    s = setting(v["maqam"], v["root"]); s["ready"] = True
    if v["status"] == "majority": s["text_ar"] += " (اتنين من التلاتة متفقين، راجع المقام.)"
    return s
