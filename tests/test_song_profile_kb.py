import os, sys, tempfile
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import song_profile as SP, knowledge as KB
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
sr = 22050; bpm = 120; beat = 60 / bpm
def kick(t0, y):
    k = int(t0 * sr); t = np.arange(4000) / sr; y[k:k + 4000] += 0.8 * np.sin(2 * np.pi * 60 * t) * np.exp(-t * 20)
def hat(t0, y):
    k = int(t0 * sr); y[k:k + 400] += 0.2 * np.random.default_rng(int(t0 * 1000)).normal(0, 1, 400) * np.exp(-np.arange(400) / 80)
y = np.zeros(int(sr * 48)); 
for b in range(int(48 / beat)):
    t = b * beat
    if t < 16 or t >= 32:                       # sections: quiet(kick only) / dense (kick+hats+tone) / quiet
        kick(t, y) if b % 1 == 0 and t < 16 else None
    else:
        kick(t, y); hat(t + beat / 2, y); y[int(t * sr):int(t * sr) + int(beat * sr)] += 0.15 * np.sin(2 * np.pi * 440 * np.arange(int(beat * sr)) / sr)
d = tempfile.mkdtemp(); p = os.path.join(d, "ref.wav"); sf.write(p, np.clip(y, -1, 1).astype(np.float32), sr)
r = SP.profile(p)
ok(r["ok"] and abs(r["tempo"] - 120) < 6 or abs(r["tempo"] - 60) < 4 or abs(r["tempo"] - 240) < 8, f"tempo plausible ({r['tempo']})")
ok(len(r["sections"]) >= 2 and max(s["relative_energy"] for s in r["sections"]) == 1.0, f"sections found ({[ (s['start'], s['relative_energy']) for s in r['sections']]})")
mid = [s for s in r["sections"] if 14 <= s["start"] <= 18 or (s["start"] < 16 < s["end"])]
ok(len(r["groove16"]) == 16 and max(r["groove16"]) == 1.0, "groove grid has 16 steps")
ok(SP.profile(os.path.join(d, "ref.wav"))["ok"] and not SP.profile.__defaults__ is None, "profile re-runs")
sf.write(os.path.join(d, "s.wav"), y[:sr * 3].astype(np.float32), sr); ok(not SP.profile(os.path.join(d, "s.wav"))["ok"], "too-short audio refused, no guess")
kb = os.path.join(d, "kb.json")
KB.add_rule("mahragan", "structure", "example rule", "author_assumption", "none", "unverified", kb)
KB.add_rule("mahragan", "groove", "verified example", "transcript", "VIDEO_ID", "verified_from_source", kb)
ok(len(KB.rules_for("mahragan", path=kb)) == 1 and len(KB.rules_for("mahragan", True, kb)) == 2, "unverified rules are NOT applied unless allowed")
print("ALL", n)
from mixeldabbah import style_voices as SV
from mixeldabbah.midi_engine import full_song_any
kb2 = os.path.join(d, "kb2.json")
v, pv = SV.select_voices("nasheed", kb2); ok(pv["source_type"] == "author_assumption" and pv["status"] == "unverified", "built-in genre parts are labelled author_assumption")
KB.add_rule("nasheed", "voices", '["pad"]', "transcript", "VID", "verified_from_source", kb2)
v, pv = SV.select_voices("nasheed", kb2); ok(v == ["pad"] and pv["source_type"] == "transcript", "verified rule overrides the built-in parts")
KB.add_rule("trap", "voices", '["evil_synth"]', "transcript", "VID", "verified_from_source", kb2)
v, pv = SV.select_voices("trap", kb2); ok(pv["source_type"] == "author_assumption", "rule with unknown voice name is ignored")
KB.add_rule("trap", "voices", '["pad"]', "transcript", "VID2", "unverified", kb2)
v, pv = SV.select_voices("trap", kb2); ok(v == STYLE_V if False else v == SV.STYLE_VOICES["trap"], "unverified rule not applied by default")
full_song_any("hijaz", "D", "trap"); ok(full_song_any.last_provenance["source_type"] == "author_assumption", "generator exposes provenance")
print("ALL2", n)
