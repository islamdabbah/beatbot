"""Genre-specific extra parts layered on the core engine for the priority styles.
Every pitch comes from the vocal's maqam scale/chords (no foreign notes). TESTED only as
MIDI structure and maqam membership; nobody has listened to these yet, so 'genre feel' is unproven."""
import random
from .maqam import maqam_scale, maqam_chords

TPQ = 480
STYLE_VOICES = {
    "mahragan": ["bass_808", "stab", "hihat"], "sasa_mahragan": ["bass_808", "stab", "hihat"],
    "trap": ["bass_808", "hihat", "pad"], "metro_trap": ["bass_808", "hihat", "pad"], "drill": ["bass_808", "hihat", "pad"],
    "classic_tarab": ["qanun"], "karem_maqsum": ["qanun"], "tamer_ballad": ["qanun", "pad"],
    "nasheed": ["pad", "daff"],
    "shaabi_pop": ["accordion"], "elabd_shaabi": ["accordion"], "hosny_pop": ["accordion"], "baladi": ["accordion"], "saidi": ["accordion"],
}
DENS = {"intro": 0.6, "verse": 0.85, "chorus": 1.0, "hook": 1.0, "refrain": 0.95, "fill": 0.5, "break": 0.4, "outro": 0.6}
PATTERN808 = {"mahragan": [0, 3, 6, 8, 11, 14], "trap": [0, 7, 10, 14], "drill": [0, 6, 11, 14]}

def build(style_id, voices, structures, structure, maqam, root, octave=4, seed=1):
    rng = random.Random(seed + 99)
    scale = maqam_scale(maqam, root, octave); chords = maqam_chords(maqam, root, octave)
    bar = TPQ * 4; s16 = bar // 16
    out = {v: [] for v in voices}
    bar_i = 0
    sec_list = structure if isinstance(structure, (list, tuple)) else structures[structure]
    for sec, nbars, prog in sec_list:
        d = DENS.get(sec, 0.8)
        for b in range(nbars):
            deg = prog[b % len(prog)]; ch = chords[(deg - 1) % 7]["pitches"]; root_n = scale[(deg - 1) % 7]
            t0 = bar_i * bar; last = (b == nbars - 1)
            if sec != "break" or "hihat" in out:
                pass
            if "bass_808" in out and sec != "break":
                fam = "mahragan" if "mahragan" in style_id else ("drill" if style_id == "drill" else "trap")
                for k, st in enumerate(PATTERN808[fam]):
                    p = root_n - 24 if k % 4 != 3 else ch[2] - 24           # root, with a fifth-ish pickup
                    out["bass_808"].append((p, int(100 * d), s16 * (3 if k % 2 == 0 else 2), t0 + st * s16))
            if "hihat" in out:
                for st in range(0, 16, 2 if "mahragan" not in style_id else 4):
                    out["hihat"].append((42, int(70 * d), s16 // 2, t0 + st * s16))
                if "mahragan" not in style_id and (b % 2 == 1 or last):          # roll in 32nd triplet bursts
                    for k in range(6):
                        out["hihat"].append((42, 60 + k * 6, s16 // 3, t0 + 13 * s16 + k * (s16 // 2 * 2 // 3 + 1)))
            if "stab" in out and sec not in ("break", "intro"):
                for st in (0, 3, 6, 10, 12):
                    for p in ch[:3]:
                        out["stab"].append((p + 12, int(84 * d), s16, t0 + st * s16))
            if "qanun" in out:
                order = [0, 1, 2, 1] if b % 2 == 0 else [2, 1, 0, 1]
                for i in range(8):
                    out["qanun"].append((ch[order[i % 4]] + 12, int(72 * d), TPQ // 2 - 20, t0 + i * (TPQ // 2)))
            if "pad" in out:
                for p in ch[:3]:
                    out["pad"].append((p, int(60 * d), bar - 20, t0 + 4))
            if "daff" in out:
                for st, nt, v in ((0, 47, 92), (4, 45, 70), (8, 47, 88), (12, 45, 70)):
                    out["daff"].append((nt, int(v * d), s16 * 2, t0 + st * s16))
            if "accordion" in out and sec not in ("break",):
                for i, st in enumerate((0, 2, 4, 6, 8, 10, 12, 14)):
                    out["accordion"].append((ch[[0, 2, 1, 2][i % 4]] + 12, int(76 * d), s16, t0 + st * s16))
            bar_i += 1
    return out

def select_voices(style_id, kb_path=None, allow_unverified=False):
    """-> (voices, provenance). A knowledge rule {topic:'voices', rule:'["a","b"]', status:verified_from_source}
    for the style OVERRIDES the built-in list. The built-in list is labelled author_assumption."""
    import json
    from . import knowledge as KB
    for r in KB.rules_for(style_id, allow_unverified, kb_path):
        if r.get("topic") == "voices":
            try:
                v = json.loads(r["rule"])
                if isinstance(v, list) and all(x in ALLOWED_VOICES for x in v):
                    return v, {"source_type": r["source_type"], "source": r["source"], "status": r["status"]}
            except Exception:
                pass
    v = STYLE_VOICES.get(style_id)
    return (v, {"source_type": "author_assumption", "source": "builtin style_voices.py", "status": "unverified"}) if v else (None, None)

ALLOWED_VOICES = ("bass_808", "stab", "hihat", "pad", "qanun", "daff", "accordion")
