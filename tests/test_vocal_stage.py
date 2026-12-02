"""Stage 1 (vocal engineering): output exists, notes land on the maqam grid, report honest."""
import numpy as np
import soundfile as sf
from mixeldabbah import vocal_stage as VS, maqam as MQ

SR = 22050


def tone(freq, dur):
    t = np.arange(int(dur * SR)) / SR
    env = np.minimum(t * 20, 1) * np.minimum((dur - t) * 20, 1).clip(0, 1)
    return (0.6 * np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t)) * env


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def test_process_vocal_snaps_and_reports(tmp_path):
    src = tmp_path / "v.wav"
    y = np.concatenate([tone(hz(60), 0.4), np.zeros(3000), tone(hz(64), 0.4), np.zeros(3000), tone(hz(67), 0.4)])
    sf.write(str(src), y, SR)
    r = VS.process_vocal(str(src), "rast", "C", str(tmp_path), sr=SR)
    assert r["wav"].endswith("vocal_engineered.wav")
    out, osr = sf.read(r["wav"])
    assert osr == SR and len(out) > 0
    # every reported note is on the Rast/C grid after correction
    for n in r["notes"]:
        assert MQ.snap_to_maqam(n, "rast", "C") == round(n, 0) or abs(MQ.snap_to_maqam(n, "rast", "C") - n) < 0.31
    assert r["all_in_maqam"]
    assert not r["flagged"]
