"""Reference-song profile from audio: tempo, section boundaries, per-section energy, 16-step groove
grid (where onsets fall in the bar) and band balance. Pure librosa. Reliable: tempo (steady songs),
energy sections. Indicative: section boundaries, groove grid (needs a steady tempo).
NOT done here: naming instruments (needs separation + a classifier; see spec)."""
import numpy as np

def profile(path, max_sections=8):
    import librosa
    y, sr = librosa.load(path, sr=22050, mono=True)
    dur = len(y) / sr
    if dur < 8: return {"ok": False, "reason": "too short (<8 s)"}
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
    tempo = float(np.atleast_1d(tempo)[0])
    rms = librosa.feature.rms(y=y, hop_length=512)[0]; hop = 512 / sr
    # sections: boundaries from agglomerative clustering of MFCC+chroma frames, ordered by time
    feat = np.vstack([librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13), librosa.feature.chroma_stft(y=y, sr=sr)])
    k = int(min(max_sections, max(2, dur // 15)))
    bounds = librosa.segment.agglomerative(feat, k)
    times = sorted(set(float(t) for t in librosa.frames_to_time(bounds, sr=sr)) | {0.0})
    secs = []
    for a, b in zip(times, times[1:] + [dur]):
        i, j = int(a / hop), max(int(b / hop), int(a / hop) + 1)
        secs.append({"start": round(a, 1), "end": round(b, 1), "energy": round(float(np.mean(rms[i:j])), 4)})
    mx = max(s["energy"] for s in secs) or 1.0
    for s in secs: s["relative_energy"] = round(s["energy"] / mx, 2)
    # groove grid: onset positions folded into one bar of 16 steps using the beat grid
    on = librosa.onset.onset_detect(y=y, sr=sr, units="time")
    grid = np.zeros(16)
    if tempo > 40:
        bar = 4 * 60.0 / tempo
        b0 = float(librosa.frames_to_time(beats[0], sr=sr)) if len(beats) else 0.0
        for t in on: grid[int(((t - b0) % bar) / bar * 16) % 16] += 1
        grid = grid / (grid.max() or 1.0)
    S = np.abs(librosa.stft(y, n_fft=2048)); f = librosa.fft_frequencies(sr=sr, n_fft=2048)
    def band(lo, hi): return float(S[(f >= lo) & (f < hi)].mean())
    low, mid, high = band(20, 250), band(250, 4000), band(4000, 11000); tot = low + mid + high or 1.0
    return {"ok": True, "seconds": round(dur, 1), "tempo": round(tempo, 1), "sections": secs,
            "groove16": [round(float(v), 2) for v in grid], "onsets_per_sec": round(len(on) / dur, 2),
            "bands": {"low": round(low / tot, 2), "mid": round(mid / tot, 2), "high": round(high / tot, 2)}}
