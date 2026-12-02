import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, soundfile as sf
from mixeldabbah import master_analyzer as M, instrument_match as IM
SR = 22050
d = tempfile.mkdtemp()
res = []
def check(n, ok, extra=""):
    print(("PASS  " if ok else "FAIL  ") + n + (" " + extra if extra else ""), flush=True); res.append(bool(ok))
from mixeldabbah import pipeline as PL
from mixeldabbah.midi_engine import full_song_any as _fsa
_parts, _bpm, _ = _fsa("kurd", "D", "wagdy_pop", seed=3)
m0 = PL.deliver(_parts, _bpm, "kurd", "D", "wagdy_pop", [], os.path.join(d, "deliv0"))
check("pipeline with NO installed plugins: nothing faked, everything listed as missing, MIDI still written",
      all(t["plugin"] is None for t in m0["tracks"]) and len(m0["missing"]) == len(m0["tracks"]) and all(os.path.exists(os.path.join(d, "deliv0", t["midi"])) for t in m0["tracks"]))
_SURGE = os.environ.get("MED_TEST_VST3_DIR", "/tmp/surge")
if os.path.isdir(_SURGE):
    pl = IM.scan_plugins([_SURGE], probe=True)
    m1 = PL.deliver(_parts, _bpm, "kurd", "D", "wagdy_pop", pl, os.path.join(d, "deliv1"))
    wav = os.path.join(d, "deliv1", m1.get("mix", "none"))
    _lw = [t["rendered"] for t in m1["tracks"] if t["part"] == "lead" and t["rendered"]]
    yy, ss = M._load(os.path.join(d, "deliv1", _lw[0])) if _lw else (np.zeros(10), SR)  # re-analyse the lead render (mix is polyphonic)
    nn = [m for m, n in M._segment_notes(M._hz_to_midi(M.track_pitch(yy, ss)))]
    dm = M.detect_maqam_from_notes(nn)
    pk = float(np.max(np.abs(sf.read(wav)[0]))) if os.path.exists(wav) else 9
    check("REAL VST3 (Surge XT): MIDI loaded into the installed instrument, rendered, mixed; re-analysis of the lead render has kurd D among its top 3 candidates (slides pass through off-scale pitches, so top-1 is not required); peak <= -1 dBFS; drums not given to a synth",
          any(t["rendered"] for t in m1["tracks"]) and dm and any(c[0] == "kurd" and c[1] == "D" for c in dm) and pk <= 0.90 and all(not t["rendered"] for t in m1["tracks"] if t["role"] in ("percussion", "drums")), f"{dm[:1]} peak={pk:.2f} missing={[x['role'] for x in m1['missing']]}")
else:
    print("SKIP  real-VST3 pipeline test (no plugin dir at", _SURGE, ")")
print(f"PIPELINE TESTS: {sum(res)}/{len(res)}")
sys.exit(0 if all(res) else 1)
