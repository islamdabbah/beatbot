import os, sys, json, subprocess, tempfile, numpy as np, soundfile as sf
os.environ["BEATBOT_PREFS"] = tempfile.mktemp(suffix=".json")
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R)
from mixeldabbah import narrate, arrangement_flow as AF
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
sr = 22050; rng = np.random.default_rng(1)
def tone(m, d):
    t = np.arange(int(sr*d))/sr; f = 440*2**((m-69)/12); return 0.4*(np.sin(2*np.pi*f*t)+0.3*np.sin(4*np.pi*f*t))*np.minimum(1, np.minimum(t, d-t)*30)
from mixeldabbah import maqam as MQ
base = 62; sc = [base+iv for iv in MQ.MAQAMAT["hijaz"]]+[base+12]
seq = [sc[0]]+[sc[i] for i in rng.integers(0, len(sc), 28)]+[sc[0]]
p = tempfile.mktemp(suffix=".wav"); sf.write(p, np.concatenate([tone(m, .35) for m in seq]).astype("float32"), sr)
evs = list(narrate.listen_stream(p))
st = [(e["step"], e["phase"]) for e in evs if e["event"] == "status"]; print(st)
ok(evs[-1]["event"] == "done" and evs[-1]["ok"], "stream ends with done")
ok(st.index(("maqam", "doing")) < st.index(("maqam", "found")), "'doing' line comes BEFORE the 'found' line")
f = next(e for e in evs if e.get("step") == "maqam" and e["phase"] == "found")
ok(f["data"]["maqam"] == "hijaz" and f["data"]["root"] == "D" and "حجاز" in f["text_ar"], "found line carries the REAL result (حجاز على D)")
ok(any(e.get("step") == "autotune" and e["phase"] == "found" for e in evs), "autotune line follows the maqam result")
bad = list(narrate.listen_stream("/nonexistent.wav")); ok(bad[-1]["ok"] is False and any(e.get("phase") == "failed" for e in bad), "unreadable file -> says it failed, no fake progress")
noise = tempfile.mktemp(suffix=".wav"); sf.write(noise, (rng.normal(0, .1, sr*8)).astype("float32"), sr)
e2 = list(narrate.listen_stream(noise)); ok(not any(e.get("step") == "maqam" and e["phase"] == "found" for e in e2), "noise never gets a 'found maqam' line")
# through the real service process: multiple JSON lines
pr = subprocess.run([sys.executable, "-m", "mixeldabbah.service"], input=json.dumps({"cmd": "listen_stream", "audio": p}) + "\n", capture_output=True, text=True, cwd=R, timeout=90)
lines = [json.loads(l) for l in pr.stdout.splitlines() if l.startswith("{")]
ok(len(lines) >= 8 and lines[-1]["event"] == "done", f"service streams {len(lines)} JSON lines then done")
msgs = []; AF.step("عايز مقام حجاز على D", AF.new_state(), tempfile.mkdtemp(), emit=msgs.append)
ok(len(msgs) >= 7 and "الشكل 3 جاهز" in msgs[-1], f"generation narrates: {msgs[:3]}")
from mixeldabbah import maqam as _MQ, maqam_names as _MN
ok(all(k in _MN.AR for k in _MQ.MAQAMAT), "every maqam id has an Arabic name")
ok(not any(c.isascii() and c.isalpha() for c in f["text_ar"].split("المقام")[1].split("على")[0]), f"narration uses the Arabic name: {f['text_ar']}")
from mixeldabbah import pipeline as PL
from mixeldabbah.midi_engine import full_song_any
parts, bpm, _ = full_song_any("hijaz", "D", "classic_tarab", seed=7); m2 = []
PL.deliver(parts, bpm, "hijaz", "D", "classic_tarab", [], tempfile.mkdtemp(), emit=m2.append)
ok(len(m2) >= 3 and any("بدوّر على الآلات" in x for x in m2) and any("مفيش" in x for x in m2), f"mix/master narration with no plugins is honest: {m2[-1]}")
from mixeldabbah import reference_flow as RF
m3 = []; RF.propose("x", resolver=lambda q: {"title": "Song A", "url": "u", "embed_url": "e", "id": "i"}, emit=m3.append); ok(len(m3) == 2 and "Song A" in m3[1], "YouTube step narrated (search, found)")
m4 = []; RF.propose("x", resolver=lambda q: None, emit=m4.append); ok("ملقيتش" in m4[1], "YouTube not-found narrated honestly")
pr = subprocess.run([sys.executable, "-m", "mixeldabbah.service"], input=json.dumps({"cmd": "yt_search", "query": "عمرو دياب", "n": 3}) + "\n", capture_output=True, text=True, cwd=R, timeout=90)
L = [json.loads(l) for l in pr.stdout.splitlines() if l.startswith("{")]
ok(L[0]["event"] == "status" and L[-1].get("ok") and len(L[-1]["results"]) >= 1, "service: status lines then the reply (yt_search)")
from mixeldabbah import styles as _ST, maqam_names as _MN2
ok(all(not any(c.isascii() and c.isalpha() for c in _MN2.style_ar(x.id)) for x in _ST.STYLE_LIST), "every built-in style id maps to an Arabic name")
ok("طرب كلاسيكي" in msgs[0], f"generation line shows Arabic style: {msgs[0]}")
print("ALL", n)
