"""Cleanup for speech, sung vocals and Quran recitation. Gain, filters and spectral
gating ONLY: no resampling, no pitch shift, no time stretch, so length and pitch
are unchanged by construction (verified in tests). Mild by default: recitation
has natural room tails that heavy gating would damage.
Steps: DC removal, high-pass (rumble), spectral-gate denoise (noise floor from the
quietest frames), loudness normalise (ITU BS.1770 via pyloudnorm), peak ceiling."""
import numpy as np

def _stft_gate(y, sr, reduction_db=10.0, n_fft=2048, hop=512):
    from scipy.signal import stft, istft
    f, t, Z = stft(y, sr, nperseg=n_fft, noverlap=n_fft - hop)
    mag = np.abs(Z)
    frame_e = mag.mean(axis=0)
    quiet = frame_e <= np.percentile(frame_e, 10)
    noise = mag[:, quiet].mean(axis=1, keepdims=True) if quiet.any() else mag.min(axis=1, keepdims=True)
    gain_floor = 10 ** (-reduction_db / 20)
    thr = noise * 1.8
    g = np.clip((mag - noise) / np.maximum(mag, 1e-9), 0, 1)           # soft Wiener-like gate
    g = np.where(mag > thr, 1.0, np.maximum(g, gain_floor))
    from scipy.ndimage import uniform_filter
    g = uniform_filter(g, size=(1, 3))                                  # smooth over time: fewer musical-noise artefacts
    _, out = istft(Z * g, sr, nperseg=n_fft, noverlap=n_fft - hop)
    out = out[:len(y)]
    return np.pad(out, (0, len(y) - len(out))).astype(np.float32)

def cleanup(y, sr, denoise_db=10.0, hp_hz=70.0, target_lufs=-18.0, ceiling_db=-1.0):
    """y mono float array. Returns (out, report). Same length as input."""
    from scipy.signal import butter, sosfiltfilt
    y = np.asarray(y, dtype=np.float32)
    n = len(y)
    rep = {"in_peak_db": round(20 * np.log10(np.max(np.abs(y)) + 1e-9), 1)}
    y = y - float(np.mean(y))
    y = sosfiltfilt(butter(4, hp_hz, "highpass", fs=sr, output="sos"), y).astype(np.float32)
    if denoise_db > 0:
        y = _stft_gate(y, sr, denoise_db)
    try:
        import pyloudnorm as pyln
        m = pyln.Meter(sr)
        lufs = m.integrated_loudness(y)
        if np.isfinite(lufs):
            y = (y * 10 ** ((target_lufs - lufs) / 20)).astype(np.float32)
            rep["lufs_before"] = round(float(lufs), 1); rep["lufs_target"] = target_lufs
    except Exception as e:
        rep["loudness"] = f"skipped: {str(e)[:60]}"
    ceil = 10 ** (ceiling_db / 20)
    pk = float(np.max(np.abs(y))) + 1e-9
    if pk > ceil:
        y = y * (ceil / pk)               # gain only: no clipping, no limiter colouring
    rep["out_peak_db"] = round(20 * np.log10(np.max(np.abs(y)) + 1e-9), 1)
    rep["length_unchanged"] = len(y) == n
    return y, rep
