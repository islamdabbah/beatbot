import os, sys, tempfile
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import maqam_gate as G, maqam as MQ
from mixeldabbah.midi_engine import full_song_any, parts_to_midi
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
sr = 22050
def tone(m, d):
    t = np.arange(int(sr * d)) / sr; f = 440 * 2 ** ((m - 69) / 12)
    return 0.4 * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.minimum(1, np.minimum(t, d - t) * 30)
def vocal(maqam, root, seed=1):
    rng = np.random.default_rng(seed); base = 60 + MQ.NOTE_NAMES.index(root)
    sc = [base + iv for iv in MQ.MAQAMAT[maqam]] + [base + 12]
    seq = [sc[0]] + [sc[i] for i in rng.integers(0, len(sc), 28)] + [sc[0]]
    return np.concatenate([tone(m, 0.35) for m in seq])
d = tempfile.mkdtemp()
def wav(name, y): p = os.path.join(d, name); sf.write(p, y.astype(np.float32), sr); return p
def mids(maqam, root, tag):
    parts, bpm, _ = full_song_any(maqam, root, "classic_tarab", seed=7)
    files = parts_to_midi({k: v for k, v in parts.items() if v}, bpm=bpm); out = []
    for k, m in files.items():
        p = os.path.join(d, f"{tag}_{k}.mid"); m.save(p); out.append(p)
    return out
for mq, rt in [("kurd", "D"), ("hijaz", "D"), ("bayati", "D"), ("rast", "C")]:
    v = G.analyze_vocal(wav(f"v_{mq}.wav", vocal(mq, rt)))
    ok(v["status"] in ("agree", "majority") and v["root"] == rt, f"vocal {mq}/{rt}: status={v['status']} -> {v.get('maqam')}/{v.get('root')} votes={[ (e['name'],e['maqam'],e['root']) for e in v['estimators']]}")
vp = wav("v.wav", vocal("hijaz", "D"))
r = G.gate(vp, mids("hijaz", "D", "ok"), "hijaz", "D"); ok(r["verdict"] == "pass" and r["deliver"], "matching music passes")
r = G.gate(vp, mids("nahawand", "A", "bad")); ok(r["verdict"] == "flag" and not r["deliver"], "mismatch without fixer is FLAGGED, not delivered")
r = G.gate(vp, mids("nahawand", "A", "bad2"), "nahawand", "A", regenerate=lambda m, rt: mids(m, rt, "fix")); ok(r["verdict"] == "fixed" and r["deliver"], f"mismatch fixed by regeneration ({r.get('after_fix')})")
r = G.gate(vp, mids("hijaz", "D", "c"), "kurd", "D"); ok(not (r["verdict"] == "pass"), "claimed maqam differs from the vocal -> not a silent pass")
noise = wav("n.wav", np.random.default_rng(0).normal(0, 0.1, sr * 8)); r = G.gate(noise, mids("hijaz", "D", "n")); ok(r["verdict"] == "flag", "noise/unclear vocal -> flag")
print("ALL", n)
