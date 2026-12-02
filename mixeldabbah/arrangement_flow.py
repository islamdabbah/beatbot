"""Chat flow, step by step on his command, NO vocalist:
 idea in chat -> N arrangement options (MIDI) -> his pick -> 'mix+master' on the pick.
State is a plain dict the caller stores and passes back (the plugin keeps it).
The maqam must be named in the chat (or come from his own track via 'listen'); we
never pick one silently. Options = same maqam/root/style, different seeds."""
import os, re, json
from . import maqam as MQ, styles as ST, layout

SEEDS = [7, 11, 23]
_ORD = [("1", ("1", "الاول", "الأول", "first", "one", "واحد")), ("2", ("2", "التاني", "الثاني", "second", "two", "اتنين")),
        ("3", ("3", "التالت", "الثالث", "third", "three", "تلاتة"))]
ROOTS = ["C#", "D#", "F#", "G#", "A#", "C", "D", "E", "F", "G", "A", "B"]

AR_MAQAM = {"كرد": "kurd", "كورد": "kurd", "حجاز": "hijaz", "نهاوند": "nahawand", "راست": "rast", "بياتي": "bayati",
            "صبا": "saba", "عجم": "ajam", "سيكا": "sikah", "نكريز": "nikriz", "هزام": "huzam"}

_STYLE_ALIASES = {"شعبي": "shaabi_pop", "مهرجان": "mahragan", "مهرجانات": "mahragan", "طرب": "classic_tarab", "رومانسي": "tamer_ballad", "راب": "hiphop", "هيب هوب": "hiphop", "شرقي": "oriental_dance"}

def _find_style(t):
    """Whole-word match only (substring matching made 'حجاز' hit the style 'جاز')."""
    t = norm_ar(t.lower())
    pad = " " + re.sub(r"[^\w\u0600-\u06FF#&]+", " ", t) + " "
    best = None
    for s in ST.STYLE_LIST:
        for name in (s.id, norm_ar(s.name_ar.lower()), s.name_en.lower()):
            if f" {name} " in pad and (best is None or len(name) > best[0]):
                best = (len(name), s)
    for k, sid in _STYLE_ALIASES.items():
        if f" {k} " in pad and (best is None or len(k) > best[0]):
            best = (len(k), next(x for x in ST.STYLE_LIST if x.id == sid))
    return best[1] if best else None

import unicodedata
AR_ROOT = {"دو": "C", "ري": "D", "مي": "E", "فا": "F", "صول": "G", "لا": "A", "سي": "B"}
_MQ_ALIASES = {"بيات": "bayati", "بياتى": "bayati", "كورد": "kurd", "حجازكار": "hijazkar", "نهاوند": "nahawand", "سيكاه": "sikah", "عجم": "ajam", "هزام": "huzam"}

def norm_ar(t):
    """Egyptian-typing normalisation: drop tashkeel/tatweel, unify alef, ya/alef-maqsura, ta-marbuta, stretched letters."""
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c)).replace("ـ", "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        t = t.replace(a, b)
    return re.sub(r"(.)\1{2,}", r"\1", t)

def parse_idea(text):
    t = norm_ar(text.lower())
    mq = next((v for k, v in AR_MAQAM.items() if k in t), None) or next((m for m in sorted(MQ.MAQAMAT, key=len, reverse=True) if m.replace("_", " ") in t or m in t), None)
    root = next((r for r in ROOTS if re.search(rf"(?<![a-z]){r.lower()}(?![a-z#])", t) or re.search(rf"on {r.lower()}\b", t)), None)
    if not root:
        m = re.search(r"(?:على|علي|ع|نغمه|درجه|من)\s+(?:ال)?(دو|ري|مي|فا|صول|لا|سي)(?![\u0600-\u06FF])", t)
        root = AR_ROOT.get(m.group(1)) if m else None
    if not mq:
        mq = next((v for k, v in _MQ_ALIASES.items() if k in t), None)
    st = _find_style(t)
    return {"maqam": mq, "root": root, "style": st.id if st else None}

def _preferred_style(maqam):
    """Default style when he did not name one: the one his past accepts/rejects favour (local prefs),
    else classic_tarab. Only changes the default; he can always say another style."""
    try:
        from . import prefs
        cands = [{"style": x, "maqam": maqam} for x in ("classic_tarab", "shaabi_pop", "mahragan", "nasheed", "baladi", "trap")]
        best = prefs.rank(cands)[0]
        if prefs.score(best)[1] > 0 and prefs.score(best)[0] > prefs.score(cands[0])[0]:
            return best["style"]
    except Exception:
        pass
    return "classic_tarab"

def _log(kind, state, opt=None):
    try:
        from . import prefs
        i = state.get("idea", {}); prefs.log(kind, {"style": i.get("style"), "maqam": i.get("maqam"), "bpm": (opt or {}).get("bpm")})
    except Exception:
        pass

FALLBACK_AR = "مافهمتش الطلب ده بالظبط. لو عايز تعدّل تراك قولي اسمه واللي مش عاجبك (أهدى، أعلى، أوطى، أغيّره)، ولو عايز مساعدة اسألني 'ازاي ...'."

def _revise_in_state(text, state, outdir):
    """Per-track critique on the picked option. Returns reply or None when the text is not about a track/complaint."""
    from . import track_revise as TR
    from .midi_engine import full_song_any, parts_to_midi
    opt = state["options"][state["picked"] - 1]
    m, r, st = state["idea"]["maqam"], state["idea"]["root"], state["idea"]["style"]
    if "parts" not in state:
        parts, bpm, _ = full_song_any(m, r, st, seed=opt["seed"]); state["parts"] = {k: [list(e) for e in v] for k, v in parts.items() if v}
    tracks = [t["part"] for t in layout.order_tracks(list(state["parts"]))]
    if not (TR.find_track(text, tracks) or TR.find_action(text)):
        return None
    res = TR.revise(text, {k: [tuple(e) for e in v] for k, v in state["parts"].items()}, m, r, st, opt["bpm"], opt["seed"], tracks)
    if res["status"] in ("revised",):
        state["parts"] = {k: [list(e) for e in v] for k, v in res["parts"].items()}
        files = parts_to_midi({k: [tuple(e) for e in v] for k, v in state["parts"].items()}, bpm=opt["bpm"], maqam=m, root=r)
        files[res["track"]].save(os.path.join(opt["dir"], f"{res['track']}.mid"))
        _log("revise", state, {"track": res["track"], "action": res["action"]})
    return res["reply_ar"]

def new_state(): return {"stage": "idea", "idea": {}, "options": [], "picked": None}

def step(text, state, outdir, allow_mix=True, auto_mix=False, emit=None):
    """-> (reply_ar, state, action) action: None | 'options' | 'mix_master' (caller runs executor)."""
    state = dict(state or new_state())
    t = text.strip().lower()
    wants_mix = any(k in t for k in ("ميكس", "ماستر", "mix", "master"))
    if state["stage"] == "options":
        pick = next((k for k, ws in _ORD if any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t) for w in ws)), None)
        if pick and int(pick) <= len(state["options"]):
            state["picked"] = int(pick); state["stage"] = "picked"
            _log("accept", state, state["options"][int(pick) - 1])
            if auto_mix and allow_mix:
                state["stage"] = "done"
                return (f"اخترت الشكل {pick}. بعمل ميكس وماستر عليه بالبلجنز المنصّبة عندك.", state, "mix_master")
            if not allow_mix:
                return (f"تمام، اخترت الشكل {pick}. ملفات الميدي جاهزة في مجلد option{pick}.", state, None)
            return (f"تمام، اخترت الشكل {pick}. قولّي لما تحب أعمل ميكس وماستر عليه.", state, None)
        if any(k in t for k in ("غير", "تاني", "another", "new", "more")):
            _log("reject", state, state["options"][0] if state["options"] else None)
            state["stage"] = "idea"; state["options"] = []
            return ("تمام، ابعتلي الفكرة من جديد أو عدّل فيها.", state, None)
        return ("اختار رقم الشكل (1 أو 2 أو 3) أو قولّي عايز أشكال تانية.", state, None)
    if state["stage"] == "picked" and not wants_mix:
        rep = _revise_in_state(text, state, outdir)
        if rep: return (rep, state, None)
        from . import faq
        a = faq.answer(text)
        if a: return (a, state, None)
        return (FALLBACK_AR, state, None)
    if state["stage"] == "picked":
        if wants_mix and not allow_mix:
            return ("وضع التوزيع بس: مفيش ميكس. غيّر الوضع لو عايز ميكس وماستر.", state, None)
        if wants_mix:
            state["stage"] = "done"
            return ("ماشي، بعمل ميكس وماستر على الشكل المختار بالبلجنز المنصّبة عندك.", state, "mix_master")
        return ("الشكل متحدد. قول 'ميكس وماستر' لما تحب، أو غيّر الاختيار.", state, None)
    # stage idea (or done -> new idea)
    idea = parse_idea(text)
    merged = {**state.get("idea", {}), **{k: v for k, v in idea.items() if v}}
    state["idea"] = merged
    miss = [k for k in ("maqam", "root") if not merged.get(k)]
    if miss:
        ask = {"maqam": "المقام إيه؟ (مثلا كرد، حجاز، نهاوند)", "root": "على أنهي نغمة؟ (مثلا D)"}
        return ("محتاج: " + " و ".join(ask[m] for m in miss), state, None)
    if not merged.get("style"):
        merged["style"] = _preferred_style(merged.get("maqam")); state["assumed_style"] = True
    from .midi_engine import full_song_any, parts_to_midi
    from .patterns import export_patterns
    os.makedirs(outdir, exist_ok=True)
    opts = []
    say = emit or (lambda m: None)
    from .maqam_names import ar as _ar, style_ar as _sa
    say(f"فهمت: مقام {_ar(merged['maqam'])} على {merged['root']}، ستايل {_sa(merged['style'])}.")
    for i, seed in enumerate(SEEDS, 1):
        say(f"بعمل الشكل {i} من {len(SEEDS)}…")
        parts, bpm, structure = full_song_any(merged["maqam"], merged["root"], merged["style"], seed=seed)
        files = parts_to_midi({k: v for k, v in parts.items() if v}, bpm=bpm, maqam=merged["maqam"], root=merged["root"])
        d = os.path.join(outdir, f"option{i}"); os.makedirs(d, exist_ok=True)
        for k, m in files.items():
            m.save(os.path.join(d, f"{k}.mid"))
        pdir = os.path.join(d, "patterns"); os.makedirs(pdir, exist_ok=True)
        pats = export_patterns({k: v for k, v in parts.items() if v}, structure, bpm, pdir)
        say(f"الشكل {i} جاهز: {len([k for k in parts if parts[k]])} تراكات، سرعة {bpm}، و {len(pats)} باترن جاهزين للتركيب.")
        opts.append({"n": i, "seed": seed, "bpm": bpm, "dir": d,
                     "tracks": layout.order_tracks([k for k in parts if parts[k]]),
                     "patterns": [p["label"] for p in pats],
                     "notes": {k: len(v) for k, v in parts.items() if v}})
    state["options"] = opts; state["stage"] = "options"
    extra = " (الستايل اخترته أنا: كلاسيك طرب، قول لو عايز غيره)" if state.get("assumed_style") else ""
    return (f"عملت {len(opts)} أشكال بدون مطرب، مقام {_ar(merged['maqam'])} على {merged['root']}{extra}. اسمع واختار رقم.", state, "options")
