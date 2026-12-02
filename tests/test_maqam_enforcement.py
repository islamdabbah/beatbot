"""HARD RULE tests (his voice-note requirement): any instrument the plugin adds or
tunes must play strictly inside the detected maqam (quarter tones included).
Proves: snapping math, in-scale construction for every style/maqam/root combo,
the correction net on injected wrong notes, MIDI round-trip in_scale == 1.0,
and that revisions never leave the maqam."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import maqam as MQ
from mixeldabbah.midi_engine import (compose, full_song, full_song_any,
                                     constrain_parts_to_maqam, parts_to_midi, DRUM_PARTS)
from mixeldabbah.maqam_gate import check_midi
from mixeldabbah import track_revise as TR, autotune as AT

n = 0
def ok(c, m):
    global n; n += 1
    print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)

DRUMS = set(DRUM_PARTS)

def in_scale(parts, maqam, root):
    pcs = MQ.scale_pcs24(maqam, root)
    bad = 0
    for name, evs in parts.items():
        if name in DRUMS: continue
        for p, v, d, t in evs:
            if int(round(p * 2)) % 24 not in pcs:
                bad += 1
    return bad

# 1) snap math: every pitch on the quarter grid snaps into scale; in-scale stays put
for mq in MQ.MAQAMAT:
    for rt in MQ.NOTE_NAMES:
        pcs = MQ.scale_pcs24(mq, rt)
        for q in range(48 * 2, 84 * 2):            # C2..B6 in quarter steps
            sp = q / 2.0
            snapped = MQ.snap_to_maqam(sp, mq, rt)
            ok2 = int(round(snapped * 2)) % 24 in pcs
            if not ok2: ok(False, f"snap lands in scale ({mq} {rt} {sp})"); break
            if int(round(sp * 2)) % 24 in pcs and snapped != sp:
                ok(False, f"in-scale pitch unchanged ({mq} {rt} {sp})"); break
        else:
            continue
        break
    else:
        continue
    break
else:
    ok(True, "snap_to_maqam: all maqamat x roots x quarter-grid pitches land in scale, in-scale unchanged")

# 2) construction: full_song_any stays in-scale for representative styles/maqamat/roots
styles = ["mahragan", "khaleeji", "nasheed", "classic_tarab", "shaabi_pop", "saidi", "iraqi", "trap"]
total_notes = 0
for mq in ["rast", "bayati", "hijaz", "sikah", "kurd", "nahawand", "ajam", "dorian"]:
    for rt in ["C", "D", "F#", "A#"]:
        for st in styles:
            parts, bpm, _ = full_song_any(mq, rt, st, seed=3)
            total_notes += sum(len(v) for k, v in parts.items() if k not in DRUMS)
            bad = in_scale(parts, mq, rt)
            if bad: ok(False, f"constructed parts in-scale ({mq} {rt} {st}): {bad} bad"); break
        else:
            continue
        break
    else:
        continue
    break
else:
    ok(True, f"full_song_any in-scale for 8 maqamat x 4 roots x 8 styles ({total_notes} pitched notes)")

# 3) the correction net fixes injected wrong notes
parts, bpm, _ = full_song_any("rast", "C", "mahragan", seed=9)
pcs = MQ.scale_pcs24("rast", "C")
wrong = None
q = 60 * 2
while q % 24 in pcs: q += 1
wrong = q / 2.0
parts["lead"] = list(parts["lead"]) + [(wrong, 100, 240, 0)]
fixed_parts, fixed = constrain_parts_to_maqam(parts, "rast", "C")
ok(fixed == 1 and in_scale(fixed_parts, "rast", "C") == 0, "constrain net: injected out-of-maqam note corrected")

# 4) MIDI round trip: what we write is what the gate measures (quarter-tone maqam included)
import tempfile
for mq, rt in [("rast", "E"), ("hijaz", "D"), ("sikah", "B")]:
    parts, bpm, _ = full_song_any(mq, rt, "classic_tarab", seed=5)
    files = parts_to_midi(parts, bpm=bpm, maqam=mq, root=rt)
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for name, mfile in files.items():
            fp = os.path.join(d, name + ".mid"); mfile.save(fp); paths.append(fp)
        chk = check_midi(paths, mq, rt)
    ok(chk["in_scale"] >= 0.999, f"MIDI round-trip in_scale==1.0 ({mq} {rt}): {chk['in_scale']}")

# 5) revisions never leave the maqam (octave/regenerate/louder/simpler)
parts, bpm, _ = full_song_any("bayati", "D", "classic_tarab", seed=4)
parts = {k: [tuple(e) for e in v] for k, v in parts.items()}
for txt in ["الليد ارفعه اوكتاف", "الليد غيّره", "الباص اعلاه", "اللحن ابسطه"]:
    res = TR.revise(txt, parts, "bayati", "D", "classic_tarab", bpm, 4,
                    tracks=list(parts.keys()))
    if res["status"] == "revised":
        ok(in_scale(res["parts"], "bayati", "D") == 0, f"revise stays in maqam: '{txt}'")

# 6) autotune mask = exactly the maqam's whole-tone degrees (quarter tones stay OFF + flagged)
for mq in MQ.MAQAMAT:
    st = AT.setting(mq, "D")
    allowed = {(2 + int(x)) % 12 for x in MQ.MAQAMAT[mq] if not x % 1}   # whole degrees, root D
    extra = [n for n in st["notes_on"] if MQ.NOTE_NAMES.index(n) not in allowed]
    ok(not extra, f"autotune mask inside maqam ({mq}): {extra}")
    quarters = [x for x in MQ.MAQAMAT[mq] if x % 1]
    ok(len(st["quarter_tone_degrees"]) == len(quarters), f"quarter degrees flagged ({mq})")
    if mq == "rast":  # quarter tones must be flagged, never silently enabled
        ok(st["quarter_tone_degrees"] and not st["exact"], "autotune flags quarter-tone degrees (rast)")

print("ALL", n)
