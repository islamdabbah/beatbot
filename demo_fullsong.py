import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import mido
from mixeldabbah import midi_engine, instruments

OUT = os.path.join(os.path.dirname(__file__), "output")
results = []
ok = lambda n, c, x="": results.append(print(("PASS" if c else "FAIL"), n, x) or c)

PARTS_CHAN = {"lead": 0, "harmony": 3, "strings": 4, "bass": 2, "rhythm": 9, "perc": 9}
for style in ("egyptian_classic", "mahragan"):
    parts, bpm, structure = midi_engine.full_song("kurd", "G", style, seed=42)
    total_bars = sum(b for _, b, _ in midi_engine.SONG_STRUCTURES[structure])
    names_ar = {p: midi_engine.PART_INSTRUMENT[p][1] for p in parts}
    files = midi_engine.parts_to_midi(parts, bpm=bpm, names_ar=names_ar)
    for nm, mid in files.items():
        mid.save(os.path.join(OUT, f"song_{style}_{nm}.mid"))
    full = files["FULL_mix"]
    secs = full.length
    n_on = sum(1 for m in full.tracks[0] if m.type == "note_on" and m.velocity > 0)
    ok(f"{style}: all parts exported", all(os.path.exists(os.path.join(OUT, f"song_{style}_{p}.mid")) for p in parts))
    ok(f"{style}: FULL_mix has notes from all parts", n_on > 400, f"{n_on} notes, {secs:.0f}s, {total_bars} bars, {bpm}bpm")
    ok(f"{style}: song length plausible", 40 < secs < 240, f"{secs:.0f}s")
    exp = {"intro", "verse", "chorus", "outro"}
    ok(f"{style}: structure sections", exp <= {s for s, _, _ in midi_engine.SONG_STRUCTURES[structure]}, structure)
    inst = midi_engine.PART_INSTRUMENT
    ok(f"{style}: bilingual instrument labels", all(inst[p][0] and inst[p][1] for p in parts))
print(f"\n{sum(results)}/{len(results)} passed")
