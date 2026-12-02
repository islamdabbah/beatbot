import os, sys, tempfile
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import error_detect as E
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
sr = 22050; rng = np.random.default_rng(3)
def tone(f, d, a=0.4):
    t = np.arange(int(sr * d)) / sr
    return a * np.sin(2 * np.pi * f * t) * np.minimum(1, np.minimum(t, d - t) * 30)
# clipping
x = np.clip(tone(220, 3, 1.6), -1, 1); ok(any(i["kind"] == "clipping" for i in E.detect_clipping(x, sr)), "hard clipping detected")
ok(E.detect_clipping(tone(220, 3, 0.5), sr) == [], "clean tone: no clipping false alarm")
# levels
i, info = E.detect_levels(tone(220, 4, 0.02), sr); ok(any(k["kind"] in ("level_low",) for k in i), "quiet signal flagged")
i, info = E.detect_levels(tone(220, 4, 0.3) + 0.05, sr); ok(any(k["kind"] == "dc_offset" for k in i), "DC offset flagged")
st = np.stack([tone(220, 3), -tone(220, 3)], 1); i, _ = E.detect_levels(st.mean(1) + 0, sr, st); ok(any(k["kind"] == "phase" for k in i), "out-of-phase stereo flagged")
# off-maqam: D kurd = D Eb F G A Bb C. notes in scale then one clearly out (E natural)
def midi_hz(m): return 440 * 2 ** ((m - 69) / 12)
seq = [62, 63, 65, 67, 69, 70, 72, 70, 69, 67, 65, 63, 62, 64.0, 62, 65]   # 64 = E natural, not in kurd
y = np.concatenate([tone(midi_hz(m), 0.4) for m in seq])
iss, info = E.detect_off_maqam(y, sr, "kurd", "D")
ok(info["reliable"] and any(abs(k["t"] - 13 * 0.4) < 0.5 for k in iss), f"off-maqam note found at the right time ({[k['t'] for k in iss]})")
seq_ok = [62, 63, 65, 67, 69, 70, 72, 70, 69, 67, 65, 63, 62, 65, 63, 62]
iss2, _ = E.detect_off_maqam(np.concatenate([tone(midi_hz(m), 0.4) for m in seq_ok]), sr, "kurd", "D")
ok(len(iss2) == 0, "in-maqam melody: no false alarms")
# timing: clicks with drift vs steady
def clicks(times):
    y = np.zeros(int(sr * (times[-1] + 1)))
    for t in times:
        k = int(t * sr); y[k:k + 200] += np.hanning(200) * np.sin(2 * np.pi * 2000 * np.arange(200) / sr)
    return y.astype(np.float32)
steady = clicks([0.5 * i for i in range(40)])
iss, info = E.detect_timing(steady, sr); ok(info["reliable"] and not any(k["kind"] == "tempo_drift" for k in iss), "steady clicks: no drift reported")
drifting = clicks([0.5 * i * (1 + 0.004 * i) for i in range(40)])         # period grows: ~ +2ms per beat
iss, info = E.detect_timing(drifting, sr); ok(any(k["kind"] in ("tempo_drift", "timing_off") for k in iss) or abs(info["drift_ms_per_min"]) > 80, f"drifting clicks flagged ({info})")
# end to end
d = tempfile.mkdtemp(); p = os.path.join(d, "a.wav"); sf.write(p, np.clip(y * 4, -1, 1), sr)
r = E.analyze(p, "kurd", "D"); ok({"issues", "info", "reliability"} <= set(r) and any(k["kind"] == "clipping" for k in r["issues"]), "analyze() end to end")
r = E.analyze(p, "kurd", "D", content="quran"); ok(r["info"]["timing"].get("skipped"), "timing skipped for Quran")
print("ALL", n)
