"""Maqam-match verification gate (top priority). Sits between arrangement and delivery.
Vocal (his own track) -> independent estimators of maqam+tonic -> must AGREE, else 'review'.
Generated MIDI -> measured pitch classes -> must fit the vocal's maqam and tonic, else
FIX (regenerate on the vocal's maqam/tonic, only when the estimators agree) or FLAG.
Never returns 'pass' silently on disagreement. Estimators:
  A pyin   : pYIN f0 -> note histogram (24 bins) -> template score
  B chroma : CQT chroma with 24 bins/octave, energy-weighted -> same template score
  C basic-pitch (optional, neural; semitone-only so it cannot see quarter tones; skipped if
    its model cannot load. NOT verified to load on Windows)."""
import numpy as np
import os, sys
from . import maqam as MQ, master_analyzer as M
from .midi_engine import BEND_QUARTER
from .analysis import detect_maqam

def _hist_score(hist, ending=None):
    """Rank (maqam, root_name, score) from a 24-bin histogram, same scoring as detect_maqam."""
    hist = np.asarray(hist, float); hist = hist / (hist.sum() or 1.0)
    res = []
    for name, ivs in MQ.MAQAMAT.items():
        for root in range(12):
            tm = np.zeros(24)
            for iv in ivs: tm[(int(round(iv * 2)) + root * 2) % 24] = 1.0
            sc = float(hist[tm > 0].sum() - 1.6 * hist[tm == 0].sum() + 0.5 * hist[(root * 2) % 24]
                  + (0.3 if ending is not None and ending == (root * 2) % 24 else 0.0))
            res.append((name, MQ.NOTE_NAMES[root], sc))
    res.sort(key=lambda r: -r[2])
    return res

def _top(res):
    return {"maqam": res[0][0], "root": res[0][1], "score": round(res[0][2], 3),
            "runner_up": [res[1][0], res[1][1]] if len(res) > 1 else None}

def _enough(h, min_degrees=5):
    """Too little melodic evidence (cut/short/near-silent material) must not produce an answer:
    need >= min_degrees distinct pitch classes each carrying >= 4% of the mass."""
    h = np.asarray(h, float); t = h.sum()
    return t > 0 and int((h / t >= 0.04).sum()) >= min_degrees

def est_pyin(y, sr):
    f0 = M.track_pitch(y, sr)
    cents = M.global_tuning_cents(y, sr)
    midi = M._hz_to_midi(f0[~np.isnan(f0)]) - cents / 100.0
    if len(midi) < 200: return None      # < ~4.6 s of voiced singing: not enough evidence
    h = np.zeros(24)
    for v in midi: h[int(round(v * 2)) % 24] += 1
    if not _enough(h): return None
    tail = midi[-max(10, len(midi) // 15):]                 # closing note = qarar cue
    end = int(np.bincount([int(round(v * 2)) % 24 for v in tail]).argmax())
    out = _top(_hist_score(h, end)); out["name"] = "pyin"; out["frames"] = int(len(midi)); return out

def est_chroma(y, sr):
    import librosa
    cents = M.global_tuning_cents(y, sr)
    C = np.abs(librosa.cqt(y, sr=sr, fmin=librosa.note_to_hz("C2"), n_bins=24 * 5,
                           bins_per_octave=24, tuning=cents / 100.0)) ** 2
    prof = C.sum(axis=1).reshape(5, 24).sum(axis=0)    # bin 0 = C, quarter-tone steps
    if prof.sum() <= 0: return None
    prof = prof / prof.max()
    prof = np.where(prof > 0.25, prof, 0)               # drop noise floor between degrees
    if not _enough(prof): return None
    T = C.shape[1]; tail = C[:, int(T * 0.9):].sum(axis=1).reshape(5, 24).sum(axis=0)
    out = _top(_hist_score(prof, int(tail.argmax()))); out["name"] = "chroma24"; return out

def est_basic_pitch(path):
    try:
        if os.environ.get("BEATBOT_BASIC_PITCH") != "1": return None   # opt-in, unverified
        from basic_pitch.inference import predict
        _, _, ev = predict(path)
        midi = [e[2] for e in ev]
        if len(midi) < 10: return None
        h = np.zeros(24)
        for p in midi: h[int(round(p)) * 2 % 24] += 1
        out = _top(_hist_score(h)); out["name"] = "basic_pitch"; return out
    except Exception:
        return None

def consensus(ests):
    """Agreement on tonic AND on scale pitch-class set (names of look-alike maqamat can differ)."""
    ests = [e for e in ests if e]
    if not ests: return {"status": "no_estimate"}
    if len(ests) == 1: return {"status": "single", "maqam": ests[0]["maqam"], "root": ests[0]["root"], "estimators": ests}
    def key(e): return (e["root"], tuple(MQ.MAQAMAT[e["maqam"]]))
    from collections import Counter
    cnt = Counter(key(e) for e in ests); (k, c), = cnt.most_common(1)
    if c >= 2:
        e = next(x for x in ests if key(x) == k)
        return {"status": "agree" if c == len(ests) else "majority", "maqam": e["maqam"], "root": e["root"], "estimators": ests}
    tonic = Counter(e["root"] for e in ests).most_common(1)[0]
    return {"status": "disagree", "tonic_votes": dict(Counter(e["root"] for e in ests)), "estimators": ests}

def analyze_vocal(path):
    import librosa
    y, sr = librosa.load(path, sr=22050, mono=True)
    if len(y) / sr < 6.0:
        return {"status": "too_short", "seconds": round(len(y) / sr, 1), "estimators": []}
    return consensus([est_pyin(y, sr), est_chroma(y, sr), est_basic_pitch(path)])

def midi_profile(midi_path):
    """Duration-weighted 24-bin pitch-class histogram of pitched notes (drum channel excluded).
    Pitch-wheel bends are applied (+-2 semitone range as set by the engine), because maqam
    quarter-tones are written as note + bend: a plain MIDI reader sees the wrong note
    (pretty_midi ignores bends, which made a quarter-tone maqam look 'out of scale')."""
    import mido
    h = np.zeros(24)
    for tr in mido.MidiFile(midi_path).tracks:
        t = 0; bend = {}; on = {}
        for m in tr:
            t += m.time
            if m.type == "pitchwheel": bend[m.channel] = m.pitch
            elif m.type == "note_on" and m.velocity > 0 and m.channel != 9:
                # Only a ~quarter-tone offset is an intentional maqam pitch. Lead slide/vibrato
                # bends share the channel; a note starting mid-slide (humanize legato overlap)
                # would otherwise inherit the slide's bend and read off-maqam - a measurement
                # artifact, not a real violation (CI 9b620b1 flake, rast E 0.998).
                b = bend.get(m.channel, 0)
                qb = b if abs(abs(b) - BEND_QUARTER) <= 32 else 0
                on[(m.channel, m.note)] = (t, m.note + qb / 8192.0 * 2.0)
            elif m.type in ("note_off", "note_on") and m.channel != 9:
                st = on.pop((m.channel, m.note), None)
                if st: h[int(round(st[1] * 2)) % 24] += max(1.0, t - st[0])
    return h

def check_midi(midi_paths, maqam, root, min_in_scale=0.97):
    """Does the generated music stay inside the target maqam and sit on its tonic?"""
    h = sum(midi_profile(p) for p in midi_paths); tot = h.sum() or 1.0
    pcs = set(MQ_pcs(maqam, root))
    in_scale = float(sum(h[i] for i in pcs) / tot)
    bass_or_tonic = float(h[(MQ.NOTE_NAMES.index(root) * 2) % 24] / tot)
    return {"in_scale": round(in_scale, 3), "tonic_share": round(bass_or_tonic, 3),
            "ok": in_scale >= min_in_scale and bass_or_tonic > 0.03}

def MQ_pcs(maqam, root):
    return M.maqam_pcs24(maqam, root)

def gate(vocal_path, midi_paths, claimed_maqam=None, claimed_root=None, regenerate=None):
    """-> {verdict: pass|fixed|flag, ...}. regenerate(maqam, root) -> new midi_paths (optional).
    pass : vocal estimators agree AND the music matches that maqam+tonic AND matches the claim.
    fixed: music or claim did not match; regenerated on the vocal's maqam/tonic, then re-checked.
    flag : estimators disagree / too little vocal / fix failed: NOT delivered, human review.
    Quran or other free content is not routed through here (no music is generated for it)."""
    v = analyze_vocal(vocal_path)
    rep = {"vocal": v, "claimed": [claimed_maqam, claimed_root]}
    if v["status"] not in ("agree", "majority"):
        rep["verdict"] = "flag"
        rep["reason_ar"] = "المقديرات المستقلة ما اتفقتش على مقام وتونيك الصوت، فمش هسلّم قبل ما تأكد المقام بنفسك."
        rep["deliver"] = False; return rep
    m, r = v["maqam"], v["root"]
    rep["target"] = [m, r]
    from . import autotune as AT; rep["autotune"] = AT.setting(m, r)
    same_claim = (claimed_maqam is None) or (claimed_root == r and tuple(MQ.MAQAMAT[claimed_maqam]) == tuple(MQ.MAQAMAT[m]))
    chk = check_midi(midi_paths, m, r); rep["midi"] = chk
    if chk["ok"] and same_claim and v["status"] == "agree":
        rep["verdict"] = "pass"; rep["deliver"] = True
        rep["reason_ar"] = f"المزيكا على نفس مقام الصوت ({m} على {r}) والمقدّرين متفقين."; return rep
    if chk["ok"] and same_claim:                      # majority only: deliver but say so
        rep["verdict"] = "pass"; rep["deliver"] = True; rep["note_ar"] = "اتنين من التلاتة متفقين، التالت مختلف: راجع لو حاسس بحاجة."
        rep["reason_ar"] = f"المزيكا على مقام الصوت ({m} على {r})."; return rep
    if regenerate is None:
        rep["verdict"] = "flag"; rep["deliver"] = False
        rep["reason_ar"] = f"المزيكا مش على مقام الصوت ({m} على {r}) ومفيش إصلاح تلقائي متاح."; return rep
    new = regenerate(m, r); chk2 = check_midi(new, m, r); rep["after_fix"] = chk2
    if chk2["ok"]:
        rep["verdict"] = "fixed"; rep["deliver"] = True; rep["midi_paths"] = new
        rep["reason_ar"] = f"المزيكا كانت مش على مقام الصوت. اتعملت من جديد على {m} / {r} واتأكدت."
    else:
        rep["verdict"] = "flag"; rep["deliver"] = False
        rep["reason_ar"] = "حاولت أصلّح المقام ومنفعش. مش هسلّم من غير ما تراجع."
    return rep
