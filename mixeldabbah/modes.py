"""Work modes. The user picks one (chat or start screen); the plan lists which
existing modules run. Stub router: returns the plan, does not execute it.
Quran recitation is a content type that forbids pitch and timing changes."""
MODES = {
    "arrange": {"ar": "توزيع فقط", "steps": ["listen", "consult", "arrange", "deliver_midi_stems"]},
    "mix_master": {"ar": "ميكس وماستر فقط", "steps": ["listen", "mix_chain", "master_chain"]},
    "sound_eng": {"ar": "هندسة صوت (تنظيف وضبط)", "steps": ["listen", "cleanup", "tuning", "level"]},
    "full": {"ar": "الخط الكامل", "steps": ["listen", "consult", "arrange", "deliver_midi_stems", "mix_chain", "master_chain"]},
}
CONTENT = ("music", "vocal", "podcast", "quran")
FORBIDDEN_FOR_QURAN = {"tuning", "arrange", "deliver_midi_stems", "time_stretch", "pitch_shift", "consult"}
KEYWORDS = [("full", ("كامل", "full", "الكل")), ("arrange", ("توزيع فقط", "arrangement only", "arrange only")),
            ("mix_master", ("ميكس", "ماستر", "mix", "master")), ("sound_eng", ("هندسة", "تنظيف", "cleanup", "sound eng"))]

def detect_mode(text):
    t = text.lower()
    for mode, kws in KEYWORDS:
        if any(k in t for k in kws):
            return mode
    return None

def detect_content(text):
    t = text.lower()
    if any(k in t for k in ("قرآن", "قران", "quran", "تلاوة", "recitation")): return "quran"
    if any(k in t for k in ("بودكاست", "podcast")): return "podcast"
    if any(k in t for k in ("vocal", "غناء", "صوت مغني", "اغنية بصوت")): return "vocal"
    return "music"

def plan(mode, content="music"):
    if mode not in MODES: return {"ok": False, "error": f"unknown mode {mode}"}
    if content not in CONTENT: return {"ok": False, "error": f"unknown content {content}"}
    steps = list(MODES[mode]["steps"]); notes = []
    if content == "quran":
        if mode in ("arrange", "full"):
            return {"ok": False, "error": "quran: arrangement is not allowed; use sound_eng or mix_master"}
        steps = [s for s in steps if s not in FORBIDDEN_FOR_QURAN]
        if "cleanup" not in steps and mode == "sound_eng": steps.append("cleanup")
        notes.append("Quran: cleanup/level only. Pitch and timing are never changed.")
    if content in ("podcast", "vocal") and mode in ("arrange", "full"):
        notes.append("no arrangement for spoken audio: arrange step skipped")
        steps = [s for s in steps if s not in ("consult", "arrange", "deliver_midi_stems")] if content == "podcast" else steps
    return {"ok": True, "mode": mode, "content": content, "steps": steps, "notes": notes, "stub": True}
