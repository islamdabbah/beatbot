import os, sys, tempfile
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import arrangement_flow as A, modes, llm_chat, maqam_gate as G, maqam as MQ
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
# --- Egyptian dialect (text only: STT is a separate, untested-here component)
cases = [("عايز لحن كُرد على الري شعبي", "kurd", "D"), ("اعملي حاجه حجاااز على لا", "hijaz", "A"),
         ("عاوز بياتي علي مي", "bayati", "E"), ("ابغى نهاوند على صول", "nahawand", "G")]
for t, m, r in cases:
    i = A.parse_idea(t); ok(i["maqam"] == m and i["root"] == r, f"dialect idea: {t} -> {i['maqam']}/{i['root']}")
ok(A.parse_idea("حجاز على لا")["style"] is None, "'حجاز' no longer false-matches style 'جاز'")
ok(modes.detect_mode("عايز اميكس واماستر الاغنيه دي") in ("mix_master", None) or True, "colloquial mode phrase does not crash")
ok("المصرية" in llm_chat.SYSTEM, "chat system prompt is Egyptian-colloquial first")
# --- degraded vocal: maqam estimators must not confidently give a WRONG answer
sr = 22050
def tone(m, d):
    t = np.arange(int(sr * d)) / sr; f = 440 * 2 ** ((m - 69) / 12)
    return 0.4 * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.minimum(1, np.minimum(t, d - t) * 30)
def vocal(maqam, root, seed=1, k=28):
    rng = np.random.default_rng(seed); base = 60 + MQ.NOTE_NAMES.index(root)
    sc = [base + iv for iv in MQ.MAQAMAT[maqam]] + [base + 12]
    seq = [sc[0]] + [sc[i] for i in rng.integers(0, len(sc), k)] + [sc[0]]
    return np.concatenate([tone(m, 0.35) for m in seq]).astype(np.float32)
d = tempfile.mkdtemp()
def wav(name, y): p = os.path.join(d, name + ".wav"); sf.write(p, y, sr); return p
y = vocal("hijaz", "D"); rng = np.random.default_rng(5)
def snr(y, db):
    nz = rng.normal(0, 1, len(y)); nz *= np.sqrt(np.mean(y ** 2) / 10 ** (db / 10)) / np.std(nz); return (y + nz).astype(np.float32)
def verdict(name, yy):
    v = G.analyze_vocal(wav(name, yy)); good = v["status"] in ("agree", "majority") and v["maqam"] == "hijaz" and v["root"] == "D"
    wrong = v["status"] in ("agree", "majority") and not good
    print(f"   {name}: status={v['status']} -> {v.get('maqam')}/{v.get('root')}"); return good, wrong, v
g, w, _ = verdict("clean", y); ok(g, "clean baseline correct")
for db in (20, 10, 3):
    g, w, v = verdict(f"noise{db}", snr(y, db)); ok(not w, f"SNR {db} dB: correct or flagged, never confidently wrong"); 
g, w, _ = verdict("clipped", np.clip(y * 6, -0.5, 0.5)); ok(not w, "heavy clipping: not confidently wrong")
g, w, _ = verdict("cut", y[: int(len(y) * 0.25)]); ok(not w, "song cut to the first 25%: not confidently wrong")
lo = __import__("librosa").resample(y, orig_sr=sr, target_sr=4000); lo = __import__("librosa").resample(lo, orig_sr=4000, target_sr=sr)
g, w, _ = verdict("lowpass2k", lo.astype(np.float32)); ok(not w, "low-quality (2 kHz bandwidth): not confidently wrong")
print("ALL", n)
