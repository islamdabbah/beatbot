import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mido
from mixeldabbah.midi_engine import full_song, SONG_STRUCTURES, STYLE_PRESETS, TPQ
from mixeldabbah.patterns import export_patterns, sections_of

n = 0
def ok(cond, label):
    global n
    assert cond, f"FAIL {label}"
    n += 1; print("PASS", label)

parts, bpm, structure = full_song("kurd", "G", style="egyptian_classic")
struct = SONG_STRUCTURES[STYLE_PRESETS["egyptian_classic"]["structure"]]
with tempfile.TemporaryDirectory() as d:
    pats = export_patterns(parts, struct, bpm, d)
    ok(len(pats) == len(struct), f"one pattern per section ({len(pats)}/{len(struct)})")
    total_in, total_out = sum(len(e) for e in parts.values()), 0
    for i, p in enumerate(pats):
        mid = mido.MidiFile(p["file"])
        notes = [m for tr in mid.tracks for m in tr if m.type == "note_on" and m.velocity > 0]
        total_out += len(notes)
        ok(len(notes) > 0, f"pattern {i+1} ({p['section']}) has notes")
        # events re-zeroed: absolute time of first note_on must be < one bar
        t = 0; first = None
        for tr in mid.tracks:
            t = 0
            for m in tr:
                t += m.time
                if m.type == "note_on" and m.velocity > 0:
                    first = t if first is None else min(first, t); break
        ok(first is not None and first < TPQ * 4, f"pattern {i+1} starts at bar 0")
        # tempo present
        ok(any(m.type == "set_tempo" for m in mid.tracks[0]), f"pattern {i+1} carries tempo")
    # note_on events count: each source event yields 1 note_on (chords are separate events already)
    ok(total_out == total_in, f"no notes lost or duplicated across patterns ({total_out}=={total_in})")
    ok(pats[0]["label"].startswith("باترن"), "Arabic pattern label")
    ok(os.path.basename(pats[0]["file"]).startswith("Pattern_01"), "playlist-style filename (Pattern_01...)")
    # playlist-style track naming: drums split into named instrument tracks
    names = set()
    for p in pats:
        mid = mido.MidiFile(p["file"])
        for tr in mid.tracks:
            for m in tr:
                if m.type == "track_name":
                    names.add(m.name)
    ok(any(n in names for n in ("Kick", "Snare", "Rim")), f"drum tracks named like his FL playlist ({sorted(names)})")
    ok(any(n in names for n in ("Bass", "Lead", "Harmony")), f"melodic tracks clearly named ({sorted(names)})")

# wiring: arrangement flow exports patterns per option and narrates the count
with tempfile.TemporaryDirectory() as d:
    from mixeldabbah import arrangement_flow as AF
    lines = []
    st = AF.new_state()
    rep, st, act = AF.step("عايز توزيع مقام كرد على D ستايل كلاسيك طرب", st, d, allow_mix=False,
                           emit=lambda m: lines.append(m))
    ok(act == "options" and len(st["options"]) == 3, "flow produced 3 options")
    o1 = st["options"][0]
    import glob
    pfiles = glob.glob(os.path.join(o1["dir"], "patterns", "*.mid"))
    ok(len(pfiles) == len(o1["patterns"]) and len(pfiles) > 0, f"option1 patterns on disk ({len(pfiles)})")
    ok(any("باترن" in m and "جاهز" in m for m in lines), "narration mentions ready patterns")
    ok(all(isinstance(l, str) and l.startswith("باترن") for l in o1["patterns"]), "pattern labels in option state")

# samples scan narration
with tempfile.TemporaryDirectory() as d:
    import numpy as np, soundfile as sf
    sr = 22050
    t = np.arange(int(sr*0.3))/sr
    sf.write(os.path.join(d, "hit.wav"), (np.random.rand(len(t))-0.5)*np.exp(-t*40), sr)
    from mixeldabbah.narrate import scan_stream
    evs = list(scan_stream([d]))
    ok(evs[0]["phase"] == "doing" and "بستكشف" in evs[0]["text_ar"], "scan narration starts with doing")
    ok(evs[-1]["event"] == "done" and evs[-1]["ok"], "scan narration ends done ok")
    ok(any(e.get("step") == "scan" and e.get("phase") == "found" and "1 ملف صوت" in e["text_ar"] for e in evs), "scan found count narrated")
    ok(evs[-1]["summary"]["one_shots"] == 1, "summary counts one-shot")
    evs2 = list(scan_stream([os.path.join(d, "nonexistent")]))
    ok(any(e.get("phase") == "skipped" for e in evs2) and evs2[-1]["summary"]["count"] == 0, "empty scan narrated honestly")
print("ALL", n)
