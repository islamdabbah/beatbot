"""Empty-section detection + consult + generative fill (MIDI), keyed to the
user's own maqam and style. Nothing is generated before he picks an option.
Options: 'like_song' (built from his own detected melody notes, kept inside his
maqam), 'genre' (style template intro in his maqam), 'spoken' (a spoken intro is
audio, not MIDI: we only mark the slot and its length; speech is NOT generated).
"Generative" here = rule/template/variation generation, not a neural model."""
import numpy as np, random
from . import master_analyzer as M

def find_empty_sections(path, min_sec=2.0, thresh_db=-50.0, hop_s=0.1):
    y, sr = M._load(path)
    hop = int(sr * hop_s)
    n = len(y) // hop
    if n == 0:
        return []
    db = np.array([20 * np.log10(float(np.sqrt(np.mean(y[i*hop:(i+1)*hop] ** 2))) + 1e-9) for i in range(n)])
    quiet = db < thresh_db
    secs, start = [], None
    for i, q in enumerate(list(quiet) + [False]):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) * hop_s >= min_sec:
                secs.append({"start_s": round(start * hop_s, 1), "end_s": round(i * hop_s, 1),
                             "position": "intro" if start == 0 else ("outro" if i >= n else "middle")})
            start = None
    return secs

OPTIONS = [("like_song", "مقدمة شبه باقي الأغنية", "An intro similar to the rest of the song"),
           ("genre", "مقدمة تناسب لون الأغنية", "An intro that fits the genre"),
           ("spoken", "مقدمة كلام (مش ميدي: بنسيب مكان ومدة بس)", "A spoken intro (not MIDI: slot and length only)")]

def propose_fill(section, maqam, root, style_id):
    return {"status": "asking", "section": section, "maqam": maqam, "root": root, "style": style_id,
            "options": [{"id": i, "ar": a, "en": e} for i, a, e in OPTIONS],
            "question_ar": f"فيه جزء فاضي من {section['start_s']} لـ {section['end_s']} ثانية. تحب أحط فيه إيه؟"}

def choose(proposal, option_id):
    if option_id not in [o[0] for o in OPTIONS]:
        raise ValueError("unknown option")
    q = dict(proposal); q["status"] = "approved"; q["choice"] = option_id
    return q

def generate_fill(approved, song_notes=None, bpm=96, seed=3):
    """song_notes: MIDI pitches detected on his track (for 'like_song')."""
    if approved.get("status") != "approved":
        raise RuntimeError("not approved yet")
    sec = approved["section"]; dur = sec["end_s"] - sec["start_s"]
    ticks = int(dur * bpm / 60.0 * 480)
    ch = approved["choice"]
    if ch == "spoken":
        return {"kind": "spoken_slot", "start_s": sec["start_s"], "length_s": dur, "events": []}
    from .maqam import MAQAMAT
    pcs = set(M.maqam_pcs24(approved["maqam"], approved["root"]))
    if ch == "like_song":
        pool = [p for p in (song_notes or []) if int(round((p % 12) * 2)) % 24 in pcs]
        if not pool:
            raise RuntimeError("no usable notes from his track")
        rng = random.Random(seed); evs, t = [], 0
        while t < ticks:
            d = rng.choice([240, 480, 480, 720])
            evs.append((rng.choice(pool), 80, min(d, ticks - t), t)); t += d
        return {"kind": "like_song", "events": evs, "start_s": sec["start_s"]}
    from .midi_engine import full_song_any
    parts, _, _ = full_song_any(approved["maqam"], approved["root"], approved["style"], seed=seed)
    evs = [e for e in parts.get("lead", []) if e[3] < ticks]
    evs = [(p, v, min(d, ticks - t), t) for p, v, d, t in evs]
    return {"kind": "genre", "events": evs, "start_s": sec["start_s"]}


def fill_to_midi(fill, out_path, bpm=96, maqam=None, root=None):
    """Write a generated fill as a .mid file, offset to where the gap starts."""
    import mido
    from .midi_engine import parts_to_midi
    if fill["kind"] == "spoken_slot":
        raise RuntimeError("spoken intro has no MIDI")
    off = int(fill["start_s"] * bpm / 60.0 * 480)
    evs = [(p, v, d, t + off) for p, v, d, t in fill["events"]]
    files = parts_to_midi({"lead": evs}, bpm=bpm, cc_lanes={}, maqam=maqam, root=root)
    files["lead"].save(out_path)
    return out_path
