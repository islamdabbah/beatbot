"""Unified local asset selection (spec 26f). BeatBot decides what to use per song
from THREE local-only source types: loose sample files, installed plugin
instruments, and Kontakt libraries on the PC. Names may be Arabic OR English;
both are matched transparently. Nothing is downloaded. The goal is the best
fit for the arrangement, whatever source the sound comes from - every pick
records WHY (and a guess stays a guess).
"""
import os, re

# bilingual role keywords: role -> Arabic + English keywords (lowercase forms)
ROLE_ALIASES = {
    "oud":        ["عود", "oud", "ud"],
    "qanun":      ["قانون", "qanun", "kanun"],
    "ney":        ["ناي", "نايا", "ney", "nay"],
    "kaman":      ["كمان", "كمنجه", "كمنجة", "violin", "kaman"],
    "strings":    ["وتريات", "strings", "orchestra", "ensemble", "cello"],
    "accordion":  ["اكورديون", "أكورديون", "accordion", "accordeon"],
    "organ":      ["اورج", "أورج", "ارج", "org", "organ", "tarab"],
    "guitar":     ["جيتار", "guitar"],
    "bass":       ["باص", "bass", "808", "sub"],
    "piano":      ["بيانو", "piano", "keys", "grand"],
    "synth":      ["سينث", "synth", "lead", "pad", "saw"],
    "tabla":      ["طبلة", "دربوكة", "tabla", "darbuka", "doumbek"],
    "riq":        ["رق", "riq", "riqq", "req"],
    "daff":       ["دف", "دفوف", "daff", "daf", "frame"],
    "sajat":      ["صاجات", "صاجة", "ساجات", "sajat", "sagat", "zills", "finger cymbal"],
    "kick":       ["كيك", "kick"],
    "snare":      ["سنير", "snare"],
    "hihat":      ["هيهات", "هاي هات", "hihat", "hi-hat", "hat"],
    "clap":       ["كلاپ", "تصفيق", "clap"],
    "percussion": ["ايقاع", "إيقاع", "بيركشن", "perc", "percussion", "shaker", "conga", "bongo"],
    "brass":      ["نحاس", "brass", "horn", "trumpet"],
    "mizmar":     ["مزمار", "mizmar", "zurna"],
    "vocal":      ["فوكال", "صوت", "موال", "vocal", "voice", "choir"],
    "fx":         ["افكت", "إفكت", "fx", "riser", "impact", "sweep"],
}
KONTAKT_EXT = {".nki", ".nkm", ".nkb"}
STOPWORDS = {"the", "of", "and", "vol", "library", "kontakt", "samples", "sample",
             "pack", "loop", "loops", "wav", "one", "shot", "best", "new"}

def _tokens(text):
    t = re.sub(r"[^\w\u0600-\u06FF]+", " ", (text or "").lower())
    return [w for w in t.split() if w and w not in STOPWORDS and len(w) > 1]

def match_roles(text):
    """-> {role: hits} for any Arabic/English keyword of the role found in the text."""
    toks = _tokens(text)
    blob = " " + " ".join(toks) + " "
    hits = {}
    for role, kws in ROLE_ALIASES.items():
        n = sum(1 for k in kws if k in blob)
        if n:
            hits[role] = n
    return hits

def scan_kontakt(roots):
    """Index Kontakt instruments by walking roots for .nki/.nkm/.nkb files.
    Names come from file + parent folder names only (NKI internals are proprietary):
    the role guess is a GUESS from the name and is flagged as such."""
    out = []
    for root in roots:
        for dirpath, _dirs, names in os.walk(root):
            for fn in names:
                if os.path.splitext(fn)[1].lower() in KONTAKT_EXT:
                    folder = os.path.basename(dirpath)
                    roles = match_roles(fn + " " + folder)
                    out.append({"path": os.path.join(dirpath, fn), "kind": "kontakt",
                                "name": os.path.splitext(fn)[0], "library": folder,
                                "roles": roles, "role_guess": bool(roles)})
    return out

def match_assets(needs, kontakt=(), samples=(), limit_per_role=3):
    """needs: [(role, why)] from plan_instruments. kontakt: scan_kontakt output.
    samples: scan_library()["samples"]. -> {role: [ranked candidates]}.
    Ranking: Kontakt instrument with a role-name hit first (real instrument),
    then melodic samples/one-shots matching the role. Everything local; a missing
    role comes back empty and is reported as missing, never faked."""
    res = {}
    for role, why in needs:
        cands = []
        for k in kontakt:
            if role in k.get("roles", {}):
                cands.append({"kind": "kontakt", "path": k["path"], "name": k["name"],
                              "score": 10 + k["roles"][role], "why": f"مكتبة كونتاكت فيها {role} بالاسم"})
        for s in samples:
            if s.get("error"):
                continue
            base = os.path.splitext(os.path.basename(s["path"]))[0]
            hits = match_roles(base)
            if role in hits:
                sc = 5 + hits[role]
                if "one-shot" in s.get("type", ""):
                    sc += 1
                cands.append({"kind": "sample", "path": s["path"], "name": base,
                              "score": sc, "type": s.get("type"), "bpm": s.get("bpm"),
                              "why": f"خامة اسمها فيه {role}"})
        cands.sort(key=lambda c: -c["score"])
        res[role] = {"why": why, "candidates": cands[:limit_per_role]}
    return res
