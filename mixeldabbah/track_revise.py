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

# ---------- track-to-chat handoff (his 9:03 note: يعدّل opens that track in the chat) ----------
def open_track(track, tracks):
    """Pressing يعدّل on a track opens the chat scoped to it; the bot asks what to change.
    The button/UI side is UNTESTED (C++ editor); this is the engine handoff it calls."""
    if track not in tracks:
        return {"status": "unknown_track", "track": track,
                "reply_ar": "مش لاقي التراك ده. التراكت الموجودة: " + "، ".join(ar(t) for t in tracks)}
    return {"status": "track_open", "track": track,
            "reply_ar": f"فتحت تراك {ar(track)}. عايز تغيّر إيه فيه؟"}

# ---------- region-aware edit: fill the empty section (his example: الحتة الفاضية في الأول) ----------
FILL_WORDS = ["فاضي", "فاضية", "فاضيه", "فارغ", "فارغة", "فارغه", "ساكت", "ساكتة", "ساكته"]
POS_WORDS = {"intro": ["الاول", "الأول", "البدايه", "البداية", "المقدمه", "المقدمة", "first", "intro"],
             "outro": ["الاخر", "الآخر", "الأخر", "النهايه", "النهاية", "الختام", "end", "outro", "last"],
             "middle": ["النص", "الوسط", "النُص", "middle"]}
ARP_WORDS = ["يعريش", "عرش", "عريشه", "عريشة", "اربيجيو", "أربيجيو", "arpeggio", "arp"]
PPQ = 480
BAR = 4 * PPQ
AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"

def _ar_num(n):
    return "".join(AR_DIGITS[int(c)] for c in str(n))

def _edge_empty_bars(parts, edge):
    """How many whole bars at the song edge have no note starting in them (across all parts)."""
    starts = [a for ev in parts.values() for *_, a in ev]
    if not starts:
        return 0
    total_bars = max(1, -(-max(starts) // BAR) + 1)
    def empty(b):
        lo, hi = b * BAR, (b + 1) * BAR
        return not any(lo <= a < hi for a in starts)
    n = 0
    if edge == "intro":
        while n < total_bars and empty(n): n += 1
    else:
        while n < total_bars and empty(total_bars - 1 - n): n += 1
    return n

def find_position(text):
    t = _n(text)
    for pos, ws in POS_WORDS.items():
        if any(_n(w) in t for w in ws): return pos
    return None

def fill_empty(text, parts, maqam, root, style, bpm, seed, scoped_track=None):
    """'الحتة الفاضية في الأول، حط فيها قانون يعريش' -> fills that region only.
    Returns None when the text is not an empty-section request. Asks (never guesses) when the
    position or the instrument is missing and no track is scoped. New notes are generated from
    the maqam scale and re-checked by the hard maqam gate; every other region/track is untouched."""
    t = _n(text)
    if not any(_n(w) in t for w in FILL_WORDS):
        return None
    pos = find_position(text)
    if pos is None:
        return {"status": "ask_where", "parts": parts,
                "reply_ar": "فين الحتة الفاضية؟ في الأول ولا في الآخر ولا في النص؟"}
    edge = "intro" if pos == "intro" else ("outro" if pos == "outro" else None)
    if edge is None:
        return {"status": "ask_where", "parts": parts,
                "reply_ar": "لسه بشتغل على حواف الأغنية بس (الأول/الآخر). النص هجهزه بعدين — تقصد الأول ولا الآخر؟"}
    inst = find_track(text, list(parts)) or None
    # find_track matches words like قانون even if that part is not in parts yet
    if inst is None:
        for part, ws in TRACK_WORDS.items():
            if any(_n(w) in t for w in ws):
                inst = part; break
    if inst is None:
        inst = scoped_track
    if inst is None:
        return {"status": "ask_instrument", "parts": parts,
                "reply_ar": "أحط إيه في الحتة الفاضية؟ قانون؟ وتريات؟ أورج؟ قولي الآلة."}
    bars = _edge_empty_bars(parts, edge) or 4
    bars = min(bars, 8)
    scale = MQ.maqam_scale(maqam, root, octave=4)
    tones = [scale[0], scale[2] if len(scale) > 2 else scale[0], scale[4] if len(scale) > 4 else scale[-1]]
    arp = any(_n(w) in t for w in ARP_WORDS)
    ev = []
    if edge == "intro":
        t0 = 0
    else:
        last = max((a + d for evs in parts.values() for _, _, d, a in evs), default=0)
        t0 = -(-last // BAR) * BAR   # first empty bar after the last note
    if arp:
        step = PPQ // 2   # eighth notes
        i = 0
        for at in range(t0, t0 + bars * BAR, step):
            p = tones[i % 3] + (12 if i % 6 >= 3 else 0)
            ev.append((p, 92, step - 30, at)); i += 1
    else:
        for b in range(bars):
            for p in tones:
                ev.append((p, 88, BAR - 60, t0 + b * BAR))
    new = {k: list(v) for k, v in parts.items()}
    new.setdefault(inst, [])
    new[inst] = sorted(new[inst] + ev, key=lambda e: e[3])
    from .midi_engine import constrain_parts_to_maqam
    new, _ = constrain_parts_to_maqam(new, maqam, root)   # hard gate: the fill never leaves the maqam
    where = "أول" if edge == "intro" else "آخر"
    how = " يعريش" if arp else ""
    return {"status": "filled", "track": inst, "action": "fill_empty", "position": edge, "bars": bars,
            "parts": new,
            "reply_ar": f"حطيت {ar(inst)}{how} في {where} {_ar_num(bars)} بارات الفاضية، وباقي التراكت زي ما هي. اسمع وقولي ✓"}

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

def revise(text, parts, maqam, root, style, bpm, seed, tracks=None, scoped_track=None):
    """parts: {name: [(pitch, vel, dur, at), ...]}. -> dict(status, parts, track, action, reply_ar)
    scoped_track: the track opened via يعدّل, used when the message does not name one."""
    tracks = tracks or [k for k, v in parts.items() if v]
    fill = fill_empty(text, parts, maqam, root, style, bpm, seed, scoped_track=scoped_track)
    if fill is not None:
        return fill
    tr = find_track(text, tracks) or scoped_track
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
