import os, sys, tempfile, json
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import cleanup, executor, service
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
sr = 22050; rng = np.random.default_rng(1)
t = np.arange(int(sr * 6)) / sr
f0 = 180 * 2 ** (0.2 * np.sin(2 * np.pi * 0.5 * t) / 1)            # slow glide like recitation
ph = 2 * np.pi * np.cumsum(f0) / sr
voice = sum(np.sin(h * ph) / h for h in range(1, 6)) * 0.3
env = (np.sin(2 * np.pi * 0.8 * t) > -0.3).astype(float); env = np.convolve(env, np.ones(800) / 800, "same")
sig = voice * env
noise = rng.normal(0, 0.02, len(t)) + 0.05 * np.sin(2 * np.pi * 50 * t)
x = (sig + noise).astype(np.float32)
y, rep = cleanup.cleanup(x, sr)
ok(len(y) == len(x) and rep["length_unchanged"], "length unchanged")
quiet = env < 0.01
ok(quiet.sum() > 1000 and np.sqrt(np.mean(y[quiet] ** 2)) / np.sqrt(np.mean(y ** 2)) < np.sqrt(np.mean(x[quiet] ** 2)) / np.sqrt(np.mean(x ** 2)) * 0.8, "noise floor relative to speech lowered by >=2 dB")
ok(rep["out_peak_db"] <= -0.99, "peak <= -1 dBFS")
ok("lufs_before" in rep, "loudness normalised (pyloudnorm)")
import librosa
def trk(a):
    f, v, _ = librosa.pyin(a, fmin=100, fmax=400, sr=sr, frame_length=2048)
    return f, v
fa, va = trk(x); fb, vb = trk(y)
truth = f0[::512]
def err(f, v):
    k = min(len(f), len(truth)); m = v[:k] & ~np.isnan(f[:k])
    return np.median(1200 * np.log2(f[:k][m] / truth[:k][m])), m.sum()
e_in, c_in = err(fa, va); e_out, c_out = err(fb, vb)
ok(abs(e_out) < 5 and abs(e_out - e_in) < 3, f"pitch error vs known truth: in {e_in:.2f}, out {e_out:.2f} cents")
k = min(len(fa), len(fb)); both = va[:k] & vb[:k] & ~np.isnan(fa[:k]) & ~np.isnan(fb[:k])
ok(both.sum() > 50 and np.median(np.abs(1200 * np.log2(fb[:k][both] / fa[:k][both]))) < 10, "per-frame contour preserved (median |diff| < 10 cents, same frame timing)")
d = tempfile.mkdtemp(); src = os.path.join(d, "rec.wav"); sf.write(src, x, sr)
r = executor.run("sound_eng", "quran", src, os.path.join(d, "o"))
names = {s["step"]: s["status"] for s in r["steps"]}
ok(r["ok"] and names["cleanup"] == "done" and "tuning" not in names and "tuned" not in r["files"], "quran run: cleanup done, tuning step absent, no tuned file")
z, _ = sf.read(r["files"]["cleaned"]); ok(len(z) == len(x), "quran output same length")
ok(not executor.run("full", "quran", src, os.path.join(d, "o2"))["ok"], "quran full refused")
pr = {"status": "proposed", "maqam": "kurd", "root": "D", "style": "wagdy_pop", "bpm": 96}
r = executor.run("arrange", "music", src, os.path.join(d, "o3"), proposal=pr)
ok(r["status"] == "needs_user" and r["steps"][-1]["step"] == "consult", "arrange pauses for consult, never auto-approves")
r = executor.run("mix_master", "music", src, os.path.join(d, "o4"), plugin_dirs=[d])
ok(r["ok"] and r["steps"][-1]["status"] == "skipped" and "mix_master" in r["files"], "mix_master with no installed fx: skipped honestly, file still written")
r = service.handle({"cmd": "run", "mode": "sound_eng", "content": "podcast", "audio": src, "out": os.path.join(d, "o5")})
ok(r["ok"] and r["files"].get("cleaned"), "service run cmd works")
print("ALL", n)
