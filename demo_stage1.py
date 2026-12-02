"""Stage 1 demo + real tests: maqam engine, per-part MIDI export, humanization,
controller lanes, maqam analysis, tashreeq annotation."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import mido
from mixeldabbah import maqam, midi_engine, analysis, instruments, tashreeq, controllers

OUT = os.path.join(os.path.dirname(__file__), "output")
os.makedirs(OUT, exist_ok=True)
ok = lambda name, cond, extra="": print(("PASS" if cond else "FAIL"), name, extra) or cond
results = []

# ---- 1. maqam engine ----
s = maqam.maqam_scale("bayati", "D", 4)
results.append(ok("bayati on D has quarter-tone 2nd (E half-flat)", s[1] % 1 == 0.5, str(s)))
s = maqam.maqam_scale("kurd", "G", 4)
results.append(ok("kurd on G correct", [p % 12 for p in s] == [7, 8, 10, 0, 2, 3, 5]))
ch = maqam.maqam_chords("kurd", "G", 4)
results.append(ok("kurd i chord = G minor", ch[0]["quality"] == "minor"))
results.append(ok("maqamat count >= 8", len(maqam.list_maqamat()) >= 8))

# ---- 2. compose + per-part MIDI + controllers ----
for demo_name, mq, root, rhythm in [("kurd_G_maqsum", "kurd", "G", "maqsum"),
                                    ("bayati_D_saidi", "bayati", "D", "saidi")]:
    parts = midi_engine.compose(mq, root, 4, [1, 1, 4, 5, 1, 1, 4, 1], rhythm, 8, bpm=96, seed=42)
    cc = {
        "lead": controllers.lead_controllers(parts["lead"], seed=5),
        "chords": controllers.chord_controllers(4 * midi_engine.TPQ, 8),
    }
    names_ar = {p: instruments.part_label(p, "ar") for p in parts}
    files = midi_engine.parts_to_midi(parts, bpm=96, names_ar=names_ar, cc_lanes=cc)
    for nm, mid in files.items():
        path = os.path.join(OUT, f"{demo_name}_{nm}.mid")
        mid.save(path)
    full = files["FULL_mix"]
    msgs = [m for m in full.tracks[0]]
    n_on = [m for m in msgs if m.type == "note_on" and m.velocity > 0]
    bends = [m for m in msgs if m.type == "pitchwheel" and m.pitch != 0]
    ccs = [m for m in msgs if m.type == "control_change"]
    qt = [m for m in msgs if m.type == "pitchwheel" and m.pitch == midi_engine.BEND_QUARTER]
    results.append(ok(f"{demo_name}: notes>80", len(n_on) > 80, f"{len(n_on)} notes"))
    results.append(ok(f"{demo_name}: has slide/vibrato/pedal CC", len(ccs) > 30, f"{len(ccs)} cc"))
    if mq == "bayati":
        results.append(ok("bayati: quarter-tone bends present", len(qt) > 0, f"{len(qt)} bends"))
    # per-part files exist
    for p in ("lead", "chords", "bass", "rhythm"):
        results.append(ok(f"{demo_name}_{p}.mid written",
                          os.path.exists(os.path.join(OUT, f"{demo_name}_{p}.mid"))))
    # humanization: velocities vary
    vels = {m.velocity for m in n_on}
    results.append(ok(f"{demo_name}: velocity humanized (>8 distinct)", len(vels) > 8, f"{len(vels)} levels"))

# ---- 3. maqam analysis round-trip ----
sc = maqam.maqam_scale("kurd", "G", 4) + maqam.maqam_scale("kurd", "G", 5)
det = analysis.detect_maqam(sc * 3)
results.append(ok("analysis detects kurd on G", det[0][0] == "kurd" and det[0][1] == "G", str(det[:2])))
sc = maqam.maqam_scale("hijaz", "D", 4)
det = analysis.detect_maqam(sc * 3)
results.append(ok("analysis detects hijaz on D", det[0][0] == "hijaz" and det[0][1] == "D", str(det[:2])))
sc = maqam.maqam_scale("bayati", "D", 4)
det = analysis.detect_maqam(sc * 3)
results.append(ok("analysis detects bayati on D", det[0][0] == "bayati" and det[0][1] == "D", str(det[:2])))

# ---- 4. tashreeq on real kontakt screenshot ----
out_png = tashreeq.annotate("/downloads/image-3bb0131c.jpg", "kurd", "G",
                            os.path.join(OUT, "tashreeq_kurd_G.png"),
                            layout_path=os.path.join(OUT, "kontakt_layout.json"))
results.append(ok("tashreeq annotated", os.path.exists(out_png)))

# ---- 5. audio preview ----
from mixeldabbah import synth
wav = synth.midi_to_wav(os.path.join(OUT, "kurd_G_maqsum_FULL_mix.mid"),
                        os.path.join(OUT, "kurd_G_maqsum_preview.wav"))
results.append(ok("audio preview rendered", os.path.exists(wav)))

print(f"\n{sum(results)}/{len(results)} tests passed")
