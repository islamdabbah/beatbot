"""Pick a preset/patch for a role from preset FILES found on disk (.vstpreset,
.fxp, .fxb, .preset). Name/folder keyword scoring only: it does not listen to the
sound. Loading is done by host_render via pedalboard load_preset (VST3 .vstpreset)."""
import os
PRESET_EXT = (".vstpreset", ".fxp", ".fxb")
ROLE_PATCH_KW = {
    "oud": ["oud", "lute", "pluck", "ud"], "qanun": ["qanun", "kanun", "zither", "harp", "pluck"],
    "nay": ["nay", "ney", "flute", "reed", "wind"], "violin": ["violin", "strings", "string", "arco"],
    "strings": ["strings", "string", "ensemble", "pad"], "bass": ["bass", "sub"],
    "keys": ["piano", "keys", "epiano", "organ"], "synth": ["lead", "synth", "pad"],
    "accordion": ["accordion", "reed", "organ"], "mizmar": ["mizmar", "reed", "oboe", "wind"],
}
AVOID = ["init", "default", "noise", "fx", "riser", "sfx"]

def scan_presets(dirs):
    out = []
    for d in dirs:
        for root, _, files in os.walk(d):
            for f in files:
                if f.lower().endswith(PRESET_EXT):
                    out.append(os.path.join(root, f))
    return out

def choose(role, presets, plugin_name=""):
    """Best preset path for role or None. Score = keyword hits in file+folder name,
    +1 when the folder names the plugin, penalty for init/fx names. Deterministic."""
    kws = ROLE_PATCH_KW.get(role, [role])
    best, bs = None, 0
    for p in sorted(presets):
        low = p.lower().replace("\\", "/")
        base = os.path.splitext(os.path.basename(low))[0]
        s = sum(2 for k in kws if k in base) + sum(1 for k in kws if k in low) - sum(3 for a in AVOID if a in base)
        if plugin_name and plugin_name.lower() in low:
            s += 1
        if s > bs:
            best, bs = p, s
    return best
