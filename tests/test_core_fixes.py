"""Verification tests for Section 10 core fixes:
1) Tempo, tonic and maqam derived from user's own vocal and passed into flow_deliver
2) Arrangement length and section structure follow the vocal (no 92s fixed / no loop filler)
3) Drums path: installed kit WAVs + clearly-labeled built-in fallback
4) Maqam detection: ties, low confidence, non-Arabic refusal, chunked analysis + progress + cache
"""
import os
import sys
import tempfile
import time
import numpy as np
import soundfile as sf
import mido

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import maqam as MQ, maqam_gate as G, ensemble as EN, service
from mixeldabbah import vocal_analyze as VA, midi_engine as ME, pipeline as PL

n = 0
def ok(cond, msg):
    global n
    n += 1
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    if not cond:
        sys.exit(1)

SR = 22050

def pulsed_vocal(maqam, root, bpm, dur_s, seed=1):
    rng = np.random.default_rng(seed)
    base = 60 + MQ.NOTE_NAMES.index(root)
    sc = [base + iv for iv in MQ.MAQAMAT[maqam]] + [base + 12]
    beat_s = 60.0 / bpm
    step_s = beat_s
    total_steps = max(12, int(round(dur_s / step_s)))
    seq = [sc[0]] + [sc[i] for i in rng.integers(0, len(sc), total_steps - 2)] + [sc[0]]
    chunks = []
    for idx, m in enumerate(seq):
        f = 440.0 * 2 ** ((m - 69) / 12.0)
        n_samp = int(step_s * SR)
        t = np.arange(n_samp, dtype=np.float32) / SR
        # Sharp rhythmic attack per beat so onset tempo tracker locks onto `bpm`
        env = np.minimum(1.0, t / 0.01) * np.exp(-t * 3.5)
        env[int(n_samp * 0.85):] *= np.linspace(1.0, 0.0, n_samp - int(n_samp * 0.85))
        sig = 0.45 * (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t)) * env
        chunks.append(sig.astype(np.float32))
    return np.concatenate(chunks)

with tempfile.TemporaryDirectory() as d:
    # 1) Tempo, tonic & maqam from user's own vocal -> flow_deliver
    v_wav = os.path.join(d, "user_vocal_112.wav")
    sf.write(v_wav, pulsed_vocal("hijaz", "D", 112.0, 28.0, seed=3), SR)

    prog_msgs = []
    # 2) Chunked fast analysis with progress + cache
    rep = VA.analyze_audio_fast(v_wav, emit=prog_msgs.append, use_cache=True)
    ok(rep["ok_maqam"] and rep["maqam"] == "hijaz" and rep["root"] == "D",
       f"vocal maqam+root detected: {rep['maqam']}/{rep['root']}")
    ok(rep["bpm"] is not None and abs(rep["bpm"] - 112) <= 4,
       f"vocal tempo derived from vocal (~112 BPM, not 81): {rep['bpm']}")
    ok(len(prog_msgs) >= 1 and rep["chunks_analyzed"] >= 1,
       f"chunked analysis emitted progress ({len(prog_msgs)} msgs, {rep['chunks_analyzed']} chunks)")

    t0 = time.perf_counter()
    rep_cached = VA.analyze_audio_fast(v_wav, use_cache=True)
    ok(rep_cached.get("cached") is True and (time.perf_counter() - t0) < 0.2,
       "analysis cache hit on repeated call")

    out_short = os.path.join(d, "deliver_short")
    res_short = service.handle({
        "cmd": "flow_deliver",
        "vocal": v_wav,
        "maqam": rep["maqam"],
        "root": rep["root"],
        "out": out_short,
        "dirs": [],
    })
    ok(res_short["ok"] is True, "flow_deliver with user vocal succeeded")
    man_short = res_short["manifest"]
    ok(man_short["bpm_source"] == "vocal" and abs(man_short["bpm"] - rep["bpm"]) <= 1,
       f"flow_deliver used vocal BPM ({man_short['bpm']}, src={man_short['bpm_source']})")
    lead_mid = next(os.path.join(out_short, t["midi"]) for t in man_short["tracks"] if t["part"] == "lead")
    mid_len = mido.MidiFile(lead_mid).length
    ok(18.0 <= mid_len <= 38.0,
       f"arrangement length follows ~28s vocal (got {mid_len:.1f}s, not fixed ~92s)")

    # 3) Long song (155s): length matches + last ~60s is NOT a repeated identical 8-bar loop
    parts_long, bpm_long, struct_long = ME.full_song_any("kurd", "D", "classic_tarab", seed=7,
                                                         bpm_override=100, target_seconds=155.0)
    files_long = ME.parts_to_midi(parts_long, bpm=bpm_long, maqam="kurd", root="D")
    long_mid_path = os.path.join(d, "long_lead.mid")
    files_long["lead"].save(long_mid_path)
    long_len = mido.MidiFile(long_mid_path).length
    ok(145.0 <= long_len <= 170.0,
       f"long arrangement follows 155s target (got {long_len:.1f}s)")
    # Verify real section variation in last 60s (bar slices have distinct pitch sequences)
    bar_ticks = ME.TPQ * 4
    bars_pitches = {}
    for p, v, dur, t in parts_long["lead"]:
        b = int(t // bar_ticks)
        bars_pitches.setdefault(b, []).append(round(p, 1))
    last_bars = sorted(b for b in bars_pitches if b >= max(bars_pitches) - 24)
    chunks_8 = [tuple(tuple(bars_pitches.get(b, [])) for b in last_bars[i:i + 8])
                for i in range(0, len(last_bars) - 7, 8)]
    ok(len(chunks_8) >= 2 and len(set(chunks_8)) == len(chunks_8),
       f"no identical 8-bar loop filler in final ~60s ({len(chunks_8)} distinct 8-bar slices)")

    # 4) Drums path: installed kit + clearly-labeled built-in fallback
    kit_dir = os.path.join(d, "MyDrumKit")
    os.makedirs(kit_dir)
    t_hit = np.arange(int(0.15 * SR), dtype=np.float32) / SR
    sf.write(os.path.join(kit_dir, "kick_doum.wav"), np.sin(2 * np.pi * 65 * t_hit) * np.exp(-t_hit * 15), SR)
    sf.write(os.path.join(kit_dir, "snare_tak.wav"), np.random.default_rng(1).normal(0, 0.3, len(t_hit)) * np.exp(-t_hit * 25), SR)
    sf.write(os.path.join(kit_dir, "hihat_ka.wav"), np.random.default_rng(2).normal(0, 0.2, len(t_hit)) * np.exp(-t_hit * 40), SR)

    p_kit, b_kit, _ = ME.full_song_any("kurd", "D", "mahragan", seed=4, target_seconds=12.0)
    man_kit = PL.deliver(p_kit, b_kit, "kurd", "D", "mahragan", [], os.path.join(d, "kit_out"),
                         samples=[kit_dir], allow_drum_fallback=False)
    drum_tracks_kit = [t for t in man_kit["tracks"] if t["role"] in ("drums", "percussion")]
    ok(any(t["rendered"] and t.get("drum_source") == "installed_kit" and t["plugin"] is None for t in drum_tracks_kit),
       "drums rendered from installed kit WAVs (never assigned to melodic synth)")
    mix_kit, _ = sf.read(os.path.join(d, "kit_out", man_kit["mix"]))
    ok(float(np.max(np.abs(mix_kit))) > 0.01, "mix_master.wav with installed kit is audible")

    man_fb = PL.deliver(p_kit, b_kit, "kurd", "D", "mahragan", [], os.path.join(d, "fb_out"),
                        allow_drum_fallback=True, scan_system_kits=False)
    drum_tracks_fb = [t for t in man_fb["tracks"] if t["role"] in ("drums", "percussion")]
    ok(any(t["rendered"] and t.get("drum_source") == "builtin_drum_fallback" and t["plugin"] is None for t in drum_tracks_fb),
       "drums built-in fallback rendered and clearly labeled")
    ok(any("Built-in Drum Fallback" in note for note in man_fb["notes"]),
       "manifest notes clearly disclose built-in drum fallback")

    # 5) Maqam detection rework: ties, non-Arabic refusal, ensemble agreement fix, long chunked run
    res_aeolian = service.handle({"cmd": "flow_deliver", "maqam": "aeolian", "root": "F",
                                  "out": os.path.join(d, "aeo"), "dirs": []})
    ok(res_aeolian["ok"] is False and "غربي" in res_aeolian["reply_ar"],
       "non-Arabic label 'aeolian' refused in Arabic flow_deliver")

    noise_wav = os.path.join(d, "noise_10s.wav")
    sf.write(noise_wav, np.random.default_rng(9).normal(0, 0.1, SR * 10).astype(np.float32), SR)
    ens = EN.ensemble(noise_wav, arabic_only=True)
    ok(ens["agree"] is False and ens["refused"] is True,
       f"ensemble no longer fakes agree=True on noise (agree={ens['agree']}, refused={ens['refused']})")

    # Synthetic 3-way tie consensus check
    e1 = {"name": "pyin", "maqam": "rast", "root": "F", "score": 0.5, "margin": 0.0,
          "tied": True, "tied_candidates": [["rast", "F", 0.5], ["mahur", "F", 0.5], ["nairuz", "F", 0.5]],
          "confidence": "low"}
    e2 = dict(e1, name="chroma24")
    c_tie = G.consensus([e1, e2], arabic_only=True)
    ok(c_tie["status"] == "tie", f"3-way tie refused/flagged instead of silent pass: {c_tie['status']}")

    # 160s long song chunked analysis finishes quickly with multiple chunks
    long_wav = os.path.join(d, "long_vocal_160s.wav")
    sf.write(long_wav, pulsed_vocal("kurd", "D", 104.0, 160.0, seed=11), SR)
    long_msgs = []
    t_start = time.perf_counter()
    rep_160 = VA.analyze_audio_fast(long_wav, emit=long_msgs.append, use_cache=False)
    elapsed = time.perf_counter() - t_start
    ok(rep_160["chunks_analyzed"] >= 3 and len(long_msgs) >= 3 and rep_160["maqam"] == "kurd" and elapsed < 30.0,
       f"160s song chunked analysis finished in {elapsed:.1f}s ({rep_160['chunks_analyzed']} chunks, maqam={rep_160['maqam']})")

print(f"ALL {n}")
