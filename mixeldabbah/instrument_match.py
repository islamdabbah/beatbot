"""Dynamic per-song instrumentation + inventory of installed plugins.

plan_instruments(): decides HOW MANY and WHICH instrument roles a song needs
from style, section density and what the track already has (no fixed count).
scan_plugins(): lists VST3/VST2 files in the standard Windows folders (or any
folders given). Instrument-vs-effect is read from VST3 moduleinfo.json when the
bundle has one; otherwise it is guessed from the NAME only, and flagged so.
match_instruments(): maps needed roles to installed plugins by keyword.
Limits: names are all we know; a plugin called "Kontakt" can host any
instrument, and we cannot see which library is loaded inside it.
"""
import json, os

WIN_DIRS = [r"C:\Program Files\Common Files\VST3", r"C:\Program Files\VSTPlugins",
            r"C:\Program Files\Steinberg\VSTPlugins", r"C:\Program Files (x86)\VSTPlugins",
            r"C:\Program Files\Common Files\VST2"]

# role -> keywords in plugin names (lowercase)
ROLE_KEYWORDS = {
    "oud": ["oud", "ud ", "arabic", "oriental", "sam oud"],
    "qanun": ["qanun", "kanun", "arabic", "oriental"],
    "ney": ["ney", "nay", "flute", "arabic", "oriental"],
    "oriental_organ": ["oriental", "arabic", "org", "tarab", "organ"],
    "accordion": ["accordion", "accordeon"],
    "strings": ["string", "violin", "orchestra", "ensemble", "cello", "spitfire", "ark"],
    "piano": ["piano", "keys", "grand", "ivory", "keyscape"],
    "guitar": ["guitar", "pluck", "ample"],
    "bass": ["bass", "808", "sub"],
    "synth": ["synth", "serum", "massive", "sylenth", "vital", "pigments", "diva", "surge", "dexed", "helm"],
    "drums": ["drum", "kit", "superior", "battery", "ezdrummer", "groove"],
    "percussion": ["perc", "darbuka", "tabla", "riq", "daf", "arabic", "oriental", "dohola"],
    "brass": ["brass", "horn", "trumpet", "mizmar"],
    "sampler": ["kontakt", "sampler", "sforzando", "halion", "decent"],
}
GENERIC_HOSTS = {"sampler"}

def plan_instruments(style, density=0.5, existing=()):
    """Return [(role, why)] — count changes with style richness and density.
    `style`: mixeldabbah Style; density 0..1 = how full the arrangement should be.
    Roles already present in the track (existing) are skipped."""
    base = []
    for p in style.parts:
        role = {"lead": "oriental_organ", "harmony": "strings", "chords": "piano",
                "bass_808": "bass", "bass": "bass", "perc_kit": "drums", "drums": "drums",
                "perc_drum": "percussion", "perc": "percussion", "strings": "strings",
                "hihat_rolls": "drums", "fx": "synth"}.get(p)
        if role and role not in [b[0] for b in base]:
            base.append((role, f"style part '{p}'"))
    extras = [("oud", "oriental color"), ("qanun", "oriental color"), ("ney", "melodic color"),
              ("accordion", "folk color"), ("brass", "accents"), ("guitar", "texture"),
              ("synth", "pad / texture")]
    n_extra = int(round(density * len(extras)))
    maq = style.family in ("oriental",) if hasattr(style, "family") else True
    for role, why in extras[:n_extra]:
        if role not in [b[0] for b in base]:
            base.append((role, why))
    return [(r, w) for r, w in base if r not in set(existing)]

def _vst3_category(path):
    for cand in (os.path.join(path, "Contents", "moduleinfo.json"),
                 os.path.join(path, "moduleinfo.json")):
        if os.path.isfile(cand):
            try:
                with open(cand, encoding="utf-8") as f:
                    info = json.load(f)
                cats = " ".join(str(c.get("Category", "")) + " " + " ".join(c.get("Sub Categories", []))
                                for c in info.get("Classes", []))
                if "Instrument" in cats:
                    return "instrument"
                if cats.strip():
                    return "effect"
            except Exception:
                pass
    return None

def _probe_kind(path):
    """Load the plugin with pedalboard to ask whether it is an instrument or an
    effect. Slower; a broken plugin returns None instead of crashing the scan."""
    low = os.path.basename(path).lower()
    if "beatbot" in low or "mixeldabbah" in low or "fl studio vsti" in low:
        return "instrument" if "vsti" in low else "effect"
    try:
        import pedalboard as pb
        pl = pb.load_plugin(path)
        return "instrument" if getattr(pl, "is_instrument", False) else "effect"
    except Exception:
        return None

def scan_plugins(dirs=None, probe=False):
    found = []
    for d in (WIN_DIRS if dirs is None else dirs):
        if not os.path.isdir(d):
            continue
        for root, subdirs, files in os.walk(d):
            for nm in list(subdirs) + files:
                low = nm.lower()
                if not (low.endswith(".vst3") or low.endswith(".dll")):
                    continue
                if "beatbot" in low or "mixeldabbah" in low or "fl studio vsti" in low:
                    continue
                full = os.path.join(root, nm)
                if low.endswith(".dll") and not root.lower().startswith(d.lower()):
                    continue
                kind = _vst3_category(full) if low.endswith(".vst3") and os.path.isdir(full) else None
                src = "moduleinfo" if kind else "name-guess"
                if not kind and probe and low.endswith((".vst3", ".dll")):
                    kind = _probe_kind(full)
                    src = "loaded-probe" if kind else src
                found.append({"name": os.path.splitext(nm)[0], "path": full,
                              "format": "VST3" if low.endswith(".vst3") else "VST2",
                              "kind": kind or "unknown",
                              "kind_source": src})
            # do not descend into .vst3 bundles
            subdirs[:] = [s for s in subdirs if not s.lower().endswith(".vst3")]
    return found

def match_instruments(roles, plugins):
    """roles: [(role, why)]. Returns {role: [plugin names]} best first; roles with
    no match map to []. Effects are skipped when the kind is known."""
    cands = [p for p in plugins if p["kind"] != "effect"]
    out = {}
    for role, _ in roles:
        kws = ROLE_KEYWORDS.get(role, [role])
        hits = []
        for p in cands:
            n = p["name"].lower() + " "
            score = sum(1 for k in kws if k in n)
            if score:
                hits.append((score, p["name"]))
        hits.sort(key=lambda h: -h[0])
        names = [n for _, n in hits]
        melodic = role not in ("drums", "percussion")   # a synth patch is not a drum kit
        if not names and melodic:   # any plugin KNOWN to be an instrument (generic)
            names = [p["name"] for p in cands if p["kind"] == "instrument"]
        if not names:   # fall back to generic sampler hosts
            names = [p["name"] for p in cands if any(k in p["name"].lower() for k in ROLE_KEYWORDS["sampler"])]
        out[role] = names
    return out
