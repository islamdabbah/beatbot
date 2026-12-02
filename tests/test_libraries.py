# Per-library verification: every third-party library and AI model BeatBot uses,
# exercised through the SAME call patterns the engine uses, on synthetic audio made
# in-test. User asked for this individually before delivery (Dec 2).
import os, math, tempfile
import numpy as np

SR = 22050

def _sine(freq=440.0, dur=2.0, sr=SR):
    t = np.arange(int(dur * sr)) / sr
    return (0.5 * np.sin(2 * np.pi * freq * t)).astype(np.float32), sr

def _tmp_wav(y, sr):
    import soundfile as sf
    f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    sf.write(f.name, y, sr)
    return f.name

def test_numpy_fft_finds_pitch_bin():
    y, sr = _sine(440.0)
    spec = np.abs(np.fft.rfft(y))
    peak = np.argmax(spec)
    assert abs(np.fft.rfftfreq(len(y), 1 / sr)[peak] - 440.0) < 2.0

def test_scipy_signal_stft_roundtrip_and_butter():
    from scipy.signal import stft, istft, butter, sosfiltfilt
    y, sr = _sine(440.0)
    _, _, Z = stft(y, fs=sr)
    _, x = istft(Z, fs=sr)
    assert len(x) >= len(y) - sr // 4 and not np.isnan(x).any()
    sos = butter(4, 1000, fs=sr, output="sos")
    assert not np.isnan(sosfiltfilt(sos, y)).any()

def test_scipy_ndimage_uniform_filter():
    from scipy.ndimage import uniform_filter
    a = np.zeros(100); a[50] = 10.0
    out = uniform_filter(a, size=9)
    assert out.max() < 10.0 and out.sum() > 0

def test_soundfile_wav_roundtrip():
    import soundfile as sf
    y, sr = _sine()
    p = _tmp_wav(y, sr)
    y2, sr2 = sf.read(p)
    os.unlink(p)
    assert sr2 == sr and abs(len(y2) - len(y)) < 64

def test_mido_note_roundtrip():
    import mido
    m = mido.MidiFile(); tr = mido.MidiTrack(); m.tracks.append(tr)
    tr.append(mido.Message("note_on", note=60, velocity=100, time=0))
    tr.append(mido.Message("note_off", note=60, velocity=0, time=480))
    p = tempfile.NamedTemporaryFile(suffix=".mid", delete=False).name
    m.save(p)
    m2 = mido.MidiFile(p)
    os.unlink(p)
    notes = [msg for tr in m2.tracks for msg in tr if msg.type == "note_on"]
    assert notes and notes[0].note == 60

def test_librosa_load_and_pyin_pitch():
    import librosa
    p = _tmp_wav(*_sine(440.0))
    y, sr = librosa.load(p, sr=22050, mono=True)
    f0, _, _ = librosa.pyin(y, fmin=80, fmax=800, sr=sr)
    os.unlink(p)
    med = np.nanmedian(f0)
    assert abs(med - 440.0) < 5.0, f"pyin median {med}"

def test_librosa_chroma_and_beat():
    import librosa
    sr = 22050
    y = np.zeros(sr * 2, dtype=np.float32)
    for i in range(4):
        start = int(i * 0.5 * sr)
        y[start:start + 200] = 0.9  # clicks at 120bpm
    chroma = librosa.feature.chroma_stft(y=y, sr=sr)
    assert chroma.shape[0] == 12
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    assert 100 <= float(np.atleast_1d(tempo)[0]) <= 140

def test_pedalboard_builtin_master_chain():
    from mixeldabbah.host_render import builtin_master_chain
    import pedalboard as pb
    y, sr = _sine()
    out = pb.Pedalboard(builtin_master_chain())(y, sr)
    assert not np.isnan(out).any() and np.abs(out).max() <= 1.0 + 1e-3

def test_arabic_reshaper_bidi():
    import arabic_reshaper
    from bidi.algorithm import get_display
    src = "إسلام دباح"
    out = get_display(arabic_reshaper.reshape(src))
    assert isinstance(out, str) and len(out) > 0 and out != src

def test_PIL_image_create():
    from PIL import Image
    img = Image.new("RGB", (64, 64), (0, 0, 0))
    assert img.size == (64, 64)

# ---- AI models (the ones BeatBot actually ships) ----

def test_basic_pitch_model_transcribes_sine():
    pytest = __import__("pytest")
    pytest.importorskip("basic_pitch")
    from basic_pitch.inference import predict, Model
    from basic_pitch import ICASSP_2022_MODEL_PATH
    import pathlib
    onnx = pathlib.Path(ICASSP_2022_MODEL_PATH).parent / "nmp.onnx"
    y, sr = _sine(440.0, dur=2.0)
    p = _tmp_wav(y, sr)
    _, midi_data, note_events = predict(p, Model(str(onnx)))
    os.unlink(p)
    notes = [n for n in midi_data.instruments[0].notes] if midi_data.instruments else []
    assert notes, "basic-pitch found no notes in a clean 440Hz sine"
    assert any(abs(n.pitch - 69) <= 2 for n in notes), "expected a note near A4 (69)"

def test_demucs_htdemucs_6s_separates():
    pytest = __import__("pytest")
    demucs = pytest.importorskip("demucs")
    from mixeldabbah.master_analyzer import separate_stems
    sr = 44100
    t = np.arange(int(1.5 * sr)) / sr
    mix = (0.4 * np.sin(2 * np.pi * 220 * t) + 0.2 * np.sin(2 * np.pi * 880 * t)).astype(np.float32)
    p = _tmp_wav(mix, sr)
    outdir = tempfile.mkdtemp()
    stems = separate_stems(p, outdir)
    os.unlink(p)
    assert stems, "demucs returned no stems"

def test_llm_offline_fallback_is_honest():
    from mixeldabbah.llm_chat import route
    def dead_http(url, headers, body, timeout=5):
        raise OSError("no network")
    out = route("اختبار", lambda t: {"intent": "chat", "reply_ar": "رد احتياطي صادق"}, env={}, http=dead_http)
    assert out["via"] == "keywords" and "احتياطي" in out["reply_ar"]

def test_matchering_reference_mastering():
    import soundfile as sf, tempfile, os
    from mixeldabbah.host_render import master_with_reference
    sr = 44100
    t = np.arange(2 * sr) / sr
    d = tempfile.mkdtemp()
    tgt = os.path.join(d, "t.wav"); ref = os.path.join(d, "r.wav"); out = os.path.join(d, "o.wav")
    sf.write(tgt, (0.3 * np.sin(2 * np.pi * 110 * t)).astype(np.float32), sr)
    sf.write(ref, (0.5 * np.sin(2 * np.pi * 110 * t) + 0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32), sr)
    ok = master_with_reference(tgt, ref, out)
    if not ok:
        # surface the real exception on CI instead of the swallowed False
        import traceback
        from mixeldabbah.host_render import _ensure_matchering_importable
        _ensure_matchering_importable()
        import matchering as mg
        try:
            mg.process(tgt, ref, [mg.pcm24(out)])
        except Exception:
            traceback.print_exc()
    assert ok, "matchering mastering failed"
    y, _ = sf.read(out)
    assert len(y) > 0 and np.abs(y).max() <= 1.0
