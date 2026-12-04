"""Drum & percussion audio renderer:
1) Installed drum/percussion sample kits on the user's PC (e.g. FL Studio Packs/Drums
   or user-provided sample dirs).
2) Clearly-labeled built-in drum synthesis fallback when no drum VST3 or kit is
   installed and fallback is explicitly enabled (never sent to a melodic synth).
"""
import os
import numpy as np

DEFAULT_KIT_DIRS = [
    os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Image-Line", "FL Studio 21", "Data", "Patches", "Packs", "Drums"),
    os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Image-Line", "FL Studio 20", "Data", "Patches", "Packs", "Drums"),
    os.path.join(os.path.expanduser("~"), "Documents", "BeatBot", "kits"),
]

_ROLE_KEYS = {
    "kick": ("kick", "doum", "dum", "bd", "bassdrum"),
    "snare": ("snare", "tak", "sd", "rim", "clap"),
    "hat": ("hat", "hihat", "chh", "hh", "ka", "shaker"),
    "perc": ("perc", "tabla", "darbuka", "riq", "daf", "tom", "conga", "bongo"),
    "crash": ("crash", "cymbal", "ride"),
}


def _note_role(note):
    n = int(note)
    if n in (35, 36):
        return "kick"
    if n in (38, 39, 40):
        return "snare"
    if n in (37, 42, 44, 46):
        return "hat"
    if n in (49, 51, 52, 55, 57, 59):
        return "crash"
    return "perc"


def find_installed_drum_kit(extra_dirs=(), scan_defaults=True):
    """Discover installed drum WAV hits from `extra_dirs` (folder paths or sample dicts)
    and standard local kit dirs. Returns {"kit_name": str, "hits": {role: wav_path}} or None."""
    roots = []
    hits = {}
    chosen_root = None
    for item in (extra_dirs or ()):
        if isinstance(item, dict) and item.get("path") and os.path.isfile(item["path"]):
            fn = os.path.basename(item["path"])
            low = (os.path.basename(os.path.dirname(item["path"])) + " " + fn).lower()
            for role, kws in _ROLE_KEYS.items():
                if role not in hits and any(k in low for k in kws):
                    hits[role] = item["path"]
                    chosen_root = chosen_root or os.path.basename(os.path.dirname(item["path"]))
        elif isinstance(item, str):
            roots.append(item)
    if scan_defaults:
        roots += [d for d in DEFAULT_KIT_DIRS if os.path.isdir(d)]
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for dirpath, _dirs, files in os.walk(root):
            for fn in sorted(files):
                if not fn.lower().endswith((".wav", ".flac", ".aiff", ".aif")):
                    continue
                low = (os.path.basename(dirpath) + " " + fn).lower()
                full = os.path.join(dirpath, fn)
                for role, kws in _ROLE_KEYS.items():
                    if role not in hits and any(k in low for k in kws):
                        hits[role] = full
                        chosen_root = chosen_root or os.path.basename(root.rstrip("\\/"))
            if len(hits) >= len(_ROLE_KEYS):
                break
        if hits:
            break
    if not hits:
        return None
    return {"kit_name": chosen_root or "Installed Drum Kit", "hits": hits}


def _synth_hit(role, sr):
    """Built-in clean drum hit synthesizer (fallback only)."""
    if role == "kick":
        dur = 0.28
        t = np.arange(int(dur * sr), dtype=np.float32) / sr
        f = 130.0 * np.exp(-t * 28.0) + 46.0
        phase = 2.0 * np.pi * np.cumsum(f) / sr
        sig = np.sin(phase) * np.exp(-t * 11.0) * 0.85
    elif role == "snare":
        dur = 0.18
        t = np.arange(int(dur * sr), dtype=np.float32) / sr
        rng = np.random.default_rng(38)
        noise = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t * 24.0)
        body = np.sin(2.0 * np.pi * 190.0 * t) * np.exp(-t * 28.0)
        sig = 0.55 * noise + 0.45 * body
    elif role == "hat":
        dur = 0.09
        t = np.arange(int(dur * sr), dtype=np.float32) / sr
        rng = np.random.default_rng(42)
        n = rng.standard_normal(len(t)).astype(np.float32)
        hp = np.diff(n, prepend=0.0)
        sig = hp * np.exp(-t * 48.0) * 0.45
    elif role == "crash":
        dur = 0.65
        t = np.arange(int(dur * sr), dtype=np.float32) / sr
        rng = np.random.default_rng(49)
        n = rng.standard_normal(len(t)).astype(np.float32)
        hp = np.diff(n, prepend=0.0)
        sig = hp * np.exp(-t * 6.5) * 0.4
    else:  # perc / daff / tabla tak
        dur = 0.22
        t = np.arange(int(dur * sr), dtype=np.float32) / sr
        f = 240.0 * np.exp(-t * 14.0) + 125.0
        sig = np.sin(2.0 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 16.0) * 0.65
    return np.stack([sig, sig], axis=1).astype(np.float32)


def _load_hit(path, sr):
    import soundfile as sf
    y, in_sr = sf.read(path, dtype="float32", always_2d=True)
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    elif y.shape[1] > 2:
        y = y[:, :2]
    if in_sr != sr:
        import librosa
        ch0 = librosa.resample(y[:, 0], orig_sr=in_sr, target_sr=sr)
        ch1 = librosa.resample(y[:, 1], orig_sr=in_sr, target_sr=sr)
        y = np.stack([ch0, ch1], axis=1)
    max_len = int(1.5 * sr)
    return y[:max_len].astype(np.float32)


def render_drum_midi(midi_path, sr=44100, tail=1.5, kit=None, allow_builtin_fallback=False):
    """Render a drum/percussion MIDI file to stereo float32 [n, 2] audio + metadata."""
    import mido
    mf = mido.MidiFile(midi_path)
    events = []
    t = 0.0
    for msg in mf:
        t += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            events.append((t, msg.note, msg.velocity))
    total_samples = max(sr, int((mf.length + tail) * sr))
    buf = np.zeros((total_samples, 2), dtype=np.float32)

    cache = {}
    used_roles = set()
    used_kit = False
    used_fallback = False

    hits = (kit or {}).get("hits", {})
    if not hits and not allow_builtin_fallback:
        raise RuntimeError("no installed drum kit or fallback enabled")

    for ev_t, note, vel in events:
        role = _note_role(note)
        used_roles.add(role)
        if role not in cache:
            wav_path = hits.get(role) or hits.get("perc") or hits.get("kick")
            if wav_path and os.path.isfile(wav_path):
                try:
                    cache[role] = _load_hit(wav_path, sr)
                    used_kit = True
                except Exception:
                    cache[role] = None
            if cache.get(role) is None:
                if not allow_builtin_fallback:
                    continue
                cache[role] = _synth_hit(role, sr)
                used_fallback = True
        hit = cache.get(role)
        if hit is None:
            continue
        i0 = int(ev_t * sr)
        i1 = min(total_samples, i0 + len(hit))
        if i1 > i0:
            gain = float(vel) / 127.0
            buf[i0:i1] += hit[: i1 - i0] * gain

    peak = float(np.max(np.abs(buf))) + 1e-9
    ceiling = 10 ** (-1.0 / 20)
    if peak > ceiling:
        buf = buf * (ceiling / peak)

    if used_kit and not used_fallback:
        src = "installed_kit"
        label = (kit or {}).get("kit_name", "Installed Drum Kit")
    elif used_kit and used_fallback:
        src = "installed_kit+builtin_fallback"
        label = f"{(kit or {}).get('kit_name', 'Installed Drum Kit')} + Built-in Fallback"
    else:
        src = "builtin_drum_fallback"
        label = "Built-in Drum Fallback (no drum VST3 or kit installed)"

    return buf, {
        "seconds": round(mf.length, 2),
        "source": src,
        "kit": label,
        "roles_used": sorted(used_roles),
    }
