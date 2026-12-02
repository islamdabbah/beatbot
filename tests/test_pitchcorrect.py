"""Engine maqam pitch correction: off-maqam note gets shifted onto the quarter-tone grid."""
import numpy as np
from mixeldabbah import pitchcorrect as PC

SR = 22050


def tone(freq, dur, sr=SR):
    t = np.arange(int(dur * sr)) / sr
    env = np.minimum(t * 20, 1) * np.minimum((dur - t) * 20, 1).clip(0, 1)
    return (0.6 * np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t) + 0.15 * np.sin(6 * np.pi * freq * t)) * env


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def sing(midis, dur=0.5, gap=0.15):
    parts = [tone(hz(m), dur) for m in midis]
    out = []
    for p in parts:
        out += [p, np.zeros(int(gap * SR))]
    return np.concatenate(out)


def test_pitch_track_and_segments():
    y = sing([60, 64], dur=0.4)
    midi, hop = PC.pitch_track(y, SR)
    segs = PC.segment_notes(midi, hop, SR, min_dur=0.1)
    assert len(segs) == 2
    assert abs(segs[0][2] - 60) < 0.25 and abs(segs[1][2] - 64) < 0.25


def test_correction_snaps_to_maqam():
    # Rast on C: E natural (64) must move to E half-flat (63.5)
    y = sing([60, 64, 67], dur=0.45)
    corr, rep = PC.correct_to_maqam(y, SR, "rast", "C")
    shifts = {round(s["from_midi"]): s["shift_st"] for s in rep["segments"]}
    assert abs(shifts[64] - (-0.5)) < 0.25
    assert abs(shifts[60]) < 0.25 and abs(shifts[67]) < 0.25
    assert rep["all_in_maqam_after"]
    # verify the corrected AUDIO actually sounds at E-half-flat
    midi2, hop2 = PC.pitch_track(corr, SR)
    segs2 = PC.segment_notes(midi2, hop2, SR, min_dur=0.1)
    assert len(segs2) == 3
    assert abs(segs2[1][2] - 63.5) < 0.3
    assert abs(segs2[0][2] - 60) < 0.25 and abs(segs2[2][2] - 67) < 0.25


def test_large_shift_flagged_not_silent():
    # D# (63) in Hijaz/C snaps a full +1.0 st to E; with max_shift_st=0.6 it is flagged, not shifted
    y = sing([63], dur=0.45)
    corr, rep = PC.correct_to_maqam(y, SR, "hijaz", "C", max_shift_st=0.6)
    assert rep["flagged_large_shifts"] and abs(rep["flagged_large_shifts"][0]["shift_st"]) >= 0.75
