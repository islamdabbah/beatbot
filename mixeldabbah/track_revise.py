"""Per-track critique -> revision. He says (Egyptian Arabic or English) which track and what is wrong;
ONLY that track changes, every other track stays byte-identical. Pitches stay inside the maqam
(revisions are regenerate-same-maqam / thin / velocity / octave), and the maqam check is re-run.
Unknown track or unknown complaint -> asks him, never guesses."""
import re
from . import arrangement_flow as AF
from . import maqam as MQ

TRACK_WORDS = {  # part-name substring -> words he may use
 "harmony": ["اورج", "أورج", "اورغ", "أورغ", "هارموني", "harmony", "كوردات", "organ"], "strings": ["وتريات", "كمان", "سترينج", "strings"], "perc": ["بيركشن", "perc", "تمبورين"],
 "bass": ["باص", "bass", "بيس"], "lead": ["ليد", "لحن", "lead", "ميلودي", "melody"],
 "chords": ["chords", "كورد"],
 "rhythm": ["ريتم", "طبل", "درامز", "rhythm", "drums", "drum", "ايقاع", "إيقاع"],
 "808": ["808", "ثمانمية"], "hihat": ["هاي هات", "هايهات", "hihat", "hi-hat"], "pad": ["باد", "pad"],
 "qanun": ["قانون", "qanun"], "daff": ["دف", "daff"], "accordion": ["اكورديون", "أكورديون", "accordion"],
 "stab": ["ستاب", "stab"]}
ORD = {1: ["اول", "الاول", "الأول", "1", "first"], 2: ["تاني", "الثاني", "الثانى", "2", "second"], 3: ["تالت", "الثالث", "3", "third"],
       4: ["رابع", "الرابع", "4", "fourth"]}
ACTIONS = [  # (name, trigger words)
 ("simpler", ["اهدى", "أهدى", "ابسط", "أبسط", "قلل", "زحمة", "مزدحم", "كتير", "simpler", "less", "busy", "too much"]),
 ("louder", ["اعلى", "أعلى", "ارفع", "وطي مش", "مش باين", "louder", "turn up"]),
 ("softer", ["وطي", "اخفض", "أخفض", "عالي اوي", "عالي أوي", "softer", "quieter", "turn down"]),
 ("octave_up", ["اغلظ", "احد", "أحد", "ارفعه اوكتاف", "octave up", "higher"]),
 ("octave_down", ["اتخن", "اتقل", "اوطى", "أوطى", "octave down", "lower"]),
 ("regenerate", ["مش حلو", "مش عاجب", "مش عجبني", "وحش", "غيره", "غيّره", "غير", "تاني", "not good", "bad", "change", "redo"]),
]
AR = {"bass": "الباص", "lead": "الليد", "harmony": "الأورج", "strings": "الوتريات", "perc": "البيركشن", "rhythm": "الإيقاع", "qanun": "القانون", "accordion": "الأكورديون", "daff": "الدف", "pad": "الباد", "stab": "الستاب", "808": "الـ808", "hihat": "الهاي هات"}
def ar(t): return AR.get(t, t)
def _n(t): return AF.norm_ar(t.lower())

def find_track(text, tracks):
    t = _n(text)
    for part, ws in TRACK_WORDS.items():
        if any(_n(w) in t for w in ws):
            for tr in tracks:
                if part in tr.lower(): return tr
    for n, ws in ORD.items():
        if any(re.search(rf"(?<!\d){re.escape(_n(w))}(?!\d)", t) for w in ws) and ("تراك" in t or "track" in t):
            if n <= len(tracks): return tracks[n - 1]
    return None

def find_action(text):
    t = _n(text)
    for name, ws in ACTIONS[:-1]:
        if any(_n(w) in t for w in ws): return name
    if any(_n(w) in t for w in ACTIONS[-1][1]): return "regenerate"
    return None

def revise(text, parts, maqam, root, style, bpm, seed, tracks=None):
    """parts: {name: [(pitch, vel, dur, at), ...]}. -> dict(status, parts, track, action, reply_ar)"""
    tracks = tracks or [k for k, v in parts.items() if v]
    tr = find_track(text, tracks)
    if not tr:
        return {"status": "ask_track", "parts": parts, "reply_ar": "تقصد أنهي تراك؟ قولي اسمه (" + "، ".join(ar(t) for t in tracks) + ") أو رقمه."}
    act = find_action(text)
    if not act:
        return {"status": "ask_what", "track": tr, "parts": parts, "reply_ar": f"إيه اللي مش مظبوط في {ar(tr)}؟ أهدى؟ أعلى؟ أوطى؟ ولا أغيّره خالص؟"}
    new = {k: list(v) for k, v in parts.items()}
    ev = new[tr]
    if act == "simpler":
        new[tr] = [e for i, e in enumerate(ev) if i % 2 == 0 or e[1] >= 100] or ev
    elif act in ("louder", "softer"):
        f = 1.25 if act == "louder" else 0.75
        new[tr] = [(p, max(1, min(127, int(v * f))), d, a) for p, v, d, a in ev]
    elif act in ("octave_up", "octave_down") and tr not in ("rhythm", "hihat", "daff"):
        s = 12 if act == "octave_up" else -12
        new[tr] = [(p + s, v, d, a) for p, v, d, a in ev]
    elif act == "regenerate" or act.startswith("octave"):
        from .midi_engine import full_song_any
        for k in range(1, 6):
            alt, _, _ = full_song_any(maqam, root, style, seed=seed + 17 * k)
            if alt.get(tr) and alt[tr] != ev: new[tr] = alt[tr]; break
    from .midi_engine import constrain_parts_to_maqam
    new, _ = constrain_parts_to_maqam(new, maqam, root)   # hard gate: revisions never leave the maqam
    changed = new[tr] != ev
    names = {"simpler": "اتبسّط", "louder": "علا", "softer": "وطي", "octave_up": "طلع أوكتاف", "octave_down": "نزل أوكتاف", "regenerate": "اتغيّر"}
    return {"status": "revised" if changed else "unchanged", "track": tr, "action": act, "parts": new,
            "reply_ar": (f"{ar(tr)} {names.get(act, 'اتعدّل')} وباقي التراكات زي ما هي. اسمعه وقولي." if changed
                         else f"ماقدرتش أعمل التعديل ده على {ar(tr)}. جرّب تقولي أغيّره خالص.")}
