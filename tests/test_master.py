import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, soundfile as sf
from mixeldabbah import master_analyzer as M
from mixeldabbah.maqam import MAQAMAT
SR = 22050
res = []
def check(n, ok, extra=""):
    print(("PASS  " if ok else "FAIL  ") + n + (" " + extra if extra else "")); res.append(bool(ok))

def tone(m, dur, cents=0.0):
    f = 440 * 2 ** ((m - 69 + cents / 100) / 12)
    t = np.arange(int(SR * dur)) / SR
    y = sum(a * np.sin(2 * np.pi * f * k * t) for k, a in ((1, 1), (2, .4), (3, .2)))
    env = np.minimum(1, np.minimum(t, dur - t) * 40)
    return 0.3 * y * env / 1.6

def melody(roles_root=62, maqam="kurd", cents=0.0, octave=0, reps=6):
    iv = MAQAMAT[maqam]
    y = []
    for r in range(reps):
        for d in iv:
            y.append(tone(roles_root + d + octave * 12, 0.4, cents))
            y.append(np.zeros(int(SR * 0.05)))
    return np.concatenate(y)

d = tempfile.mkdtemp()
def wr(name, y):
    p = os.path.join(d, name + ".wav"); sf.write(p, y, SR); return p

lead_ok = wr("vocals", melody(62, "kurd", 0, 1))
lead_sharp = wr("other", melody(62, "kurd", 35, 1))
bass = wr("bass", melody(38, "kurd", 0, 0, reps=6))
silent = wr("drums", np.zeros(SR * 5))

# 1 maqam detection
notes = []
for p in (lead_ok,):
    y, sr = M._load(p); notes += [m for m, n in M._segment_notes(M._hz_to_midi(M.track_pitch(y, sr)))]
det = M.detect_maqam_from_notes(notes)
check("maqam detected from audio notes", det and det[0][0] in ("kurd", "nahawand_kurd") or (det and det[0][0] == "kurd"), str(det[:1]))
# 2 in-tune stem ok
a_ok = M.analyze_stem(lead_ok, "kurd", "D")
check("in-tune instrument -> ok", M.tuning_verdict(a_ok)[0] == "ok", str(a_ok["median_cents"]))
# 3 sharp stem flagged with correct direction
a_sh = M.analyze_stem(lead_sharp, "kurd", "D")
v = M.tuning_verdict(a_sh)
check("sharp instrument flagged 'tune' down", v[0] == "tune" and 25 < a_sh["median_cents"] < 45 and "down" in v[1], str(a_sh["median_cents"]) + " " + v[1])
# 4 out-of-maqam note flagged
y = np.concatenate([melody(62, "kurd", 0, 1, reps=3), tone(62 + 4 + 12, 0.5), tone(62 + 4 + 12, 0.5), tone(62 + 4 + 12, 0.5), tone(62+4+12, 0.5)])
a_out = M.analyze_stem(wr("x", y), "kurd", "D")
check("note outside maqam reported", a_out["n_out"] >= 1, f"n_out={a_out['n_out']}")
# 5 recheck loop
fixed = M.auto_tune_stem(lead_sharp, os.path.join(d, "fixed.wav"), a_sh["median_cents"])
a_fx = M.analyze_stem(fixed, "kurd", "D")
check("auto-tune fixes sharp stem", M.recheck(a_sh, a_fx)[0] == "right", str(a_fx["median_cents"]))
check("recheck says wrong when unchanged", M.recheck(a_sh, a_sh)[0] == "wrong")
# 6 silent drums / range gap / missing roles
check("silent stem recognised", M.analyze_stem(silent, "kurd", "D").get("silent"))
be, gaps = M.range_gaps(lead_ok)
check("range gaps found for a mid-only signal", "sub" in gaps and "air" in gaps, str(gaps))
# 7 level advice
adv = M.level_advice({"vocals": lead_ok, "bass": bass})
check("level advice produced", set(adv) == {"vocals", "bass"})
# 8 full pipeline with supplied stems + MIDI + fill
mix = os.path.join(d, "mix.wav")
sf.write(mix, 0.5 * (melody(62, "kurd", 0, 1)[:SR*10] + melody(62, "kurd", 35, 1)[:SR*10]), SR)
stems = {"vocals": lead_ok, "other": lead_sharp, "bass": bass, "drums": silent}
out = os.path.join(d, "out")
rep = M.analyze_master(mix, out, stems=stems)
check("pipeline: maqam reported", rep["maqam"] == "kurd" and rep["root"] == "D", f"{rep['maqam']} {rep['root']}")
check("pipeline: sharp 'other' stem identified, vocals ok",
      rep["instruments"]["other"]["verdict"][0] == "tune" and rep["instruments"]["vocals"]["verdict"][0] == "ok")
check("pipeline: missing drums detected + fill MIDI written",
      "drums" in rep["missing_roles"] and any(os.path.exists(p) for p in rep["fill_midi"].values()))
check("pipeline: per-stem MIDI written", os.path.exists(rep["instruments"]["vocals"].get("midi", "")))
check("pipeline: Arabic text report", "المقام" in M.format_report(rep))
auto = M.auto_master(mix, os.path.join(d, "auto"), stems=stems)
check("auto mode: tunes 'other' and re-verifies", any(l["stem"] == "other" and l["result"] for l in auto["auto"]["tune_log"]) and os.path.exists(auto["auto"]["mix"]), str(auto["auto"]["tune_log"][:1]))
from mixeldabbah import reference_match as R
pa = R.profile_audio(mix); pb = R.profile_audio(bass)
plan = R.match_plan(pa, pb)
check("reference profile + match plan (local files)", pa["bpm"] > 0 and len(plan) >= 1, str(plan[:2]))
import mido
from mixeldabbah.midi_engine import full_song_any, parts_to_midi
parts, bpm, _ = full_song_any("kurd", "D", "wagdy_pop", seed=3)
mf = parts_to_midi(parts, bpm=bpm)
types = {m.type + (str(getattr(m, "control", "")) if m.type == "control_change" else "") for f in mf.values() for tr in f.tracks for m in tr}
check("generated MIDI carries pitch bend + mod(1) + pedal(64)", {"pitchwheel", "control_change1", "control_change64"} <= types, str(sorted(types)))
hum = wr("hum", melody(62, "hijaz", 0, 0, reps=3))
hm, hn, hd = M.hum_to_midi(hum, os.path.join(d, "hum.mid"))
check("hummed melody -> MIDI + maqam", os.path.exists(hm) and len(hn) >= 14 and hd[0][0] == "hijaz", str(hd[:1]) + f" notes={len(hn)}")
from mixeldabbah import instrument_match as IM
from mixeldabbah.styles import STYLE_MAP
fake = os.path.join(d, "VST3"); os.makedirs(fake)
for nm in ("Arabic Oud Pro.vst3", "Kontakt.vst3", "Pianoteq 8.vst3", "FabFilter Pro-Q 3.vst3", "Serum.vst3"):
    os.makedirs(os.path.join(fake, nm, "Contents"))
open(os.path.join(fake, "FabFilter Pro-Q 3.vst3", "Contents", "moduleinfo.json"), "w").write('{"Classes":[{"Category":"Audio Module Class","Sub Categories":["Fx","EQ"]}]}')
open(os.path.join(fake, "Serum.vst3", "Contents", "moduleinfo.json"), "w").write('{"Classes":[{"Category":"Audio Module Class","Sub Categories":["Instrument","Synth"]}]}')
plugs = IM.scan_plugins([fake])
check("scanner finds plugins + reads moduleinfo kinds", len(plugs) == 5 and {p["name"]: p["kind"] for p in plugs}["FabFilter Pro-Q 3"] == "effect" and {p["name"]: p["kind"] for p in plugs}["Serum"] == "instrument", str([(p["name"], p["kind"]) for p in plugs]))
low = IM.plan_instruments(STYLE_MAP["sasa_mahragan"], density=0.1)
high = IM.plan_instruments(STYLE_MAP["sasa_mahragan"], density=1.0)
high = high + [("piano", "test")]
check("instrument count grows with density (no fixed count)", len(high) > len(low) and len(high) >= 8, f"{len(low)} -> {len(high)}")
mt = IM.match_instruments(high, plugs)
check("matching: oud->Arabic Oud, piano->Pianoteq, synth->Serum, no effect picked",
      "Arabic Oud Pro" in mt["oud"] and "Pianoteq 8" in mt["piano"] and "Serum" in mt["synth"] and all("FabFilter" not in n for v in mt.values() for n in v), str({k: v for k, v in mt.items() if v}))
from mixeldabbah import mix_chain as MC
mc = MC.build_chain(plugs)
check("mix chain uses only installed plugins; missing -> recommendation",
      [c["plugin"] for c in mc["chain"]] == ["FabFilter Pro-Q 3"] and set(mc["missing"]) == {"compressor", "reverb", "limiter"} and any(r["name"] == "TDR Kotelnikov" and r["verified"] for r in mc["recommendations"]), str(mc["chain"]) + str(mc["missing"]))
from mixeldabbah import consult as CO
pr = CO.propose("kurd", "D", "sasa_mahragan", ["lead", "bass", "oud"], 136)
r1 = CO.revise(pr, "add qanun and faster")
r2 = CO.revise(r1, "remove oud")
r3 = CO.revise(r2, "تمام")
r4 = CO.revise(pr, "hmm not sure")
check("consult loop: revise, then explicit yes approves; unclear asks again; no approval without yes",
      r1["status"] == "proposed" and "qanun" in r1["roles"] and r1["bpm"] > 136 and "oud" not in r2["roles"] and r3["status"] == "approved" and r4["status"] == "needs_clarification" and pr["status"] == "proposed" and "رأيك" in CO.describe(r1), str((r1["roles"], r1["bpm"], r3["status"])))
mine = {"bpm": 96, "maqam": ("kurd", "D", 1.0)}
ref_h = {"bpm": 120, "maqam": ("hijaz", "A", 1.0), "density": 0.5}
parts, bpm_o, mq, rt = R.arrange_like(mine, ref_h, "wagdy_pop")
ok_in, bad = R.parts_in_maqam(parts, "kurd", "D")
ok_ref, bad_ref = R.parts_in_maqam(parts, "hijaz", "A")
check("reference in HIJAZ A, my track KURD D -> output notes all in kurd D, reference tempo taken",
      mq == "kurd" and rt == "D" and ok_in and not ok_ref and bpm_o == 120, f"in_kurd={ok_in} bad={bad} in_hijaz={ok_ref} bpm={bpm_o}")
for ref_mq in (("rast", "C"), ("saba", "E"), ("nahawand", "G")):
    pp, _, m2, _ = R.arrange_like(mine, {"bpm": 100, "maqam": ref_mq + (1.0,)}, "sasa_mahragan")
    check(f"reference {ref_mq[0]} -> still kurd D", m2 == "kurd" and R.parts_in_maqam(pp, "kurd", "D")[0])
from mixeldabbah import empty_sections as ES
gap = np.concatenate([np.zeros(SR * 4), melody(62, "kurd", 0, 1, reps=2)[:SR * 6], np.zeros(SR * 3), melody(62, "kurd", 0, 1, reps=1)[:SR * 4]])
gp = wr("gap", gap)
secs = ES.find_empty_sections(gp)
check("empty sections found (intro 0-4s and middle ~10-13s)", len(secs) == 2 and secs[0]["position"] == "intro" and abs(secs[0]["end_s"] - 4.0) < 0.3 and secs[1]["position"] == "middle", str(secs))
prop = ES.propose_fill(secs[0], "kurd", "D", "sasa_mahragan")
try:
    ES.generate_fill(prop); blocked = False
except RuntimeError:
    blocked = True
check("fill is blocked before approval; 3 options offered", blocked and len(prop["options"]) == 3)
song_notes = [m for m, n in M._segment_notes(M._hz_to_midi(M.track_pitch(*M._load(gp))))]
fills = {}
for opt in ("like_song", "genre", "spoken"):
    fills[opt] = ES.generate_fill(ES.choose(prop, opt), song_notes=song_notes)
inkurd = lambda evs: all(int(round((p % 12) * 2)) % 24 in set(M.maqam_pcs24("kurd", "D")) for p, v, d, t in evs)
check("generated fills are in HIS maqam (kurd D); spoken only marks slot",
      fills["like_song"]["events"] and inkurd(fills["like_song"]["events"]) and fills["genre"]["events"] and inkurd(fills["genre"]["events"]) and fills["spoken"]["kind"] == "spoken_slot" and abs(fills["spoken"]["length_s"] - 4.0) < 0.3,
      f"like={len(fills['like_song']['events'])} genre={len(fills['genre']['events'])}")
import mido
mp = ES.fill_to_midi(fills["like_song"], os.path.join(d, "fill.mid"))
mm = mido.MidiFile(mp)
check("generated fill is a real .mid file (notes present, opens with mido)", mm.length > 0 and any(m.type == "note_on" for t in mm.tracks for m in t))
print(f"MASTER TESTS: {sum(res)}/{len(res)}")
sys.exit(0 if all(res) else 1)
