"""Our own host: loads the user's INSTALLED VST3 instruments/effects itself (via
Spotify's pedalboard), plays the generated MIDI through them, applies the
installed-effects chain, and writes audio. This is the zero-manual path: no
instrument is placed by hand. (FL Studio's scripting API cannot load plugins.)
Limits: the instrument starts with its DEFAULT patch (we cannot pick a preset
by musical meaning); plugins that need a license or a GUI-only setup may fail;
loading happens per plugin and failures are reported, not hidden."""
import os
import numpy as np

def _midi_messages(mid_path):
    import mido
    out, t = [], 0.0
    mf = mido.MidiFile(mid_path)
    for m in mf:
        t += m.time
        if m.type in ("note_on", "note_off", "control_change", "pitchwheel", "program_change"):
            out.append((m.bytes(), t))
    return out, mf.length

def render_midi(midi_path, instrument_path, sr=44100, tail=2.0, effects=(), preset_path=None):
    """Returns (audio float32 [n, 2], info dict). Raises RuntimeError on load failure."""
    import pedalboard as pb
    try:
        inst = pb.load_plugin(instrument_path)
    except Exception as e:
        raise RuntimeError(f"could not load {os.path.basename(instrument_path)}: {str(e)[:150]}")
    if not getattr(inst, "is_instrument", False):
        raise RuntimeError(f"{os.path.basename(instrument_path)} is not an instrument")
    preset_used = None
    if preset_path and preset_path.lower().endswith(".vstpreset") and hasattr(inst, "load_preset"):
        try:
            inst.load_preset(preset_path); preset_used = preset_path
        except Exception:
            preset_used = None      # keep the default patch; caller sees preset_used None
    msgs, length = _midi_messages(midi_path)
    audio = inst(msgs, duration=length + tail, sample_rate=sr, num_channels=2)
    board = pb.Pedalboard(list(effects))
    if len(board):
        audio = board(audio, sr)
    out = np.asarray(audio, dtype=np.float32)
    out = out.T if out.shape[0] == 2 else out
    peak = float(np.max(np.abs(out))) + 1e-9
    ceiling = 10 ** (-1.0 / 20)          # safety: never leave the host above -1 dBFS
    if peak > ceiling:
        out = out * (ceiling / peak)
    return out, {"seconds": length, "instrument": inst.name if hasattr(inst, "name") else os.path.basename(instrument_path),
                 "preset_used": preset_used}

def builtin_master_chain():
    """Chain from pedalboard's own built-in effects (always installed with our
    package, so never assumes anything on his machine)."""
    import pedalboard as pb
    return [pb.HighpassFilter(30), pb.Compressor(threshold_db=-14, ratio=2.0, attack_ms=20, release_ms=150),
            pb.Reverb(room_size=0.15, wet_level=0.08, dry_level=0.92), pb.Limiter(threshold_db=-1.0)]

def _ensure_matchering_importable():
    """matchering<=2.0.6 is unmaintained: it does
    `from scipy.ndimage.filters import ...` (submodule removed in modern scipy) and
    `from resampy import resample` (breaks on some Windows installs where resampy's
    numba-backed core fails to load, leaving the package without the name).
    Alias scipy.ndimage.filters, and if resampy lacks `resample`, substitute a
    scipy polyphase resampler with the same call shape - matchering only needs
    resample(x, sr_orig, sr_new, axis=..)."""
    import sys
    import scipy.ndimage as _nd
    sys.modules.setdefault("scipy.ndimage.filters", _nd)
    try:
        import resampy
        if hasattr(resampy, 'resample'):
            return
    except Exception:
        pass
    import math, types
    import numpy as _np
    from scipy.signal import resample_poly
    m = types.ModuleType('resampy')
    def resample(x, sr_orig, sr_new, axis=-1, **kw):
        g = math.gcd(int(sr_orig), int(sr_new))
        return resample_poly(_np.asarray(x), int(sr_new) // g, int(sr_orig) // g, axis=axis)
    m.resample = resample
    sys.modules['resampy'] = m

def master_with_reference(target_wav, reference_wav, out_wav):
    """Reference mastering via Matchering 2.0 (MIT): makes the target's loudness/
    tone/dynamics follow the reference song - his 'master it like THIS track' flow.
    Returns True on success; False (caller falls back to builtin chain) if
    matchering is unavailable or the files fail."""
    try:
        _ensure_matchering_importable()
        import matchering as mg
        mg.process(target_wav, reference_wav, [mg.pcm24(out_wav)])
        import os
        return os.path.isfile(out_wav) and os.path.getsize(out_wav) > 1000
    except Exception:
        return False
