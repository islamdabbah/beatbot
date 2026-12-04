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

def _hist_score(hist, ending=None, arabic_only=True):
    """Rank (maqam, root_name, score) from a 24-bin histogram, same scoring as detect_maqam."""
    hist = np.asarray(hist, float); hist = hist / (hist.sum() or 1.0)
    catalog = MQ.ARABIC_MAQAMAT if arabic_only else MQ.MAQAMAT
    res = []
    for name, ivs in catalog.items():
        for root in range(12):
            tm = np.zeros(24)
            for iv in ivs: tm[(int(round(iv * 2)) + root * 2) % 24] = 1.0
            sc = float(hist[tm > 0].sum() - 1.6 * hist[tm == 0].sum() + 0.5 * hist[(root * 2) % 24]
                  + (0.3 if ending is not None and ending == (root * 2) % 24 else 0.0))
            res.append((name, MQ.NOTE_NAMES[root], sc))
    res.sort(key=lambda r: -r[2])
    return res

def _top(res):
    best_name, best_root, best_sc = res[0]
    best_key = (best_root, tuple(MQ.MAQAMAT[best_name]))
    seen_keys = {best_key}
    tied_cands = [[best_name, best_root, round(best_sc, 3)]]
    next_distinct = None
    for name, root, sc in res[1:]:
        k = (root, tuple(MQ.MAQAMAT[name]))
        if k in seen_keys:
            continue
        seen_keys.add(k)
        if next_distinct is None:
            next_distinct = (name, root, sc)
        if abs(best_sc - sc) < 0.04:
            tied_cands.append([name, root, round(sc, 3)])
    margin = round(best_sc - next_distinct[2], 3) if next_distinct else 1.0
    tied = len(tied_cands) > 1
    if best_sc >= 0.55 and margin >= 0.05 and not tied:
        conf = "high"
    elif best_sc >= 0.30 and margin >= 0.02:
        conf = "medium"
    else:
        conf = "low"
    return {"maqam": best_name, "root": best_root, "score": round(best_sc, 3),
            "margin": margin, "tied": tied, "tied_candidates": tied_cands,
            "confidence": conf,
            "runner_up": [next_distinct[0], next_distinct[1]] if next_distinct else None}

def _enough(h, min_degrees=5):
    """Too little melodic evidence (cut/short/near-silent material) must not produce an answer:
    need >= min_degrees distinct pitch classes each carrying >= 4% of the mass."""
    h = np.asarray(h, float); t = h.sum()
    return t > 0 and int((h / t >= 0.04).sum()) >= min_degrees

def est_pyin(y, sr, f0=None, cents=None, arabic_only=True):
    if f0 is None:
        f0 = M.track_pitch(y, sr)
    if cents is None:
        cents = M.global_tuning_cents(y, sr)
    midi = M._hz_to_midi(f0[~np.isnan(f0)]) - cents / 100.0
    if len(midi) < 200: return None      # < ~4.6 s of voiced singing: not enough evidence
    h = np.zeros(24)
    for v in midi: h[int(round(v * 2)) % 24] += 1
    if not _enough(h): return None
    tail = midi[-max(10, len(midi) // 15):]                 # closing note = qarar cue
    end = int(np.bincount([int(round(v * 2)) % 24 for v in tail]).argmax())
    out = _top(_hist_score(h, end, arabic_only=arabic_only)); out["name"] = "pyin"; out["frames"] = int(len(midi)); return out

def est_chroma(y, sr, cents=None, arabic_only=True):
    import librosa
    if cents is None:
        cents = M.global_tuning_cents(y, sr)
    C = np.abs(librosa.cqt(y, sr=sr, fmin=librosa.note_to_hz("C2"), n_bins=24 * 5,
                           bins_per_octave=24, tuning=cents / 100.0)) ** 2
    prof = C.sum(axis=1).reshape(5, 24).sum(axis=0)    # bin 0 = C, quarter-tone steps
    if prof.sum() <= 0: return None
    prof = prof / prof.max()
    prof = np.where(prof > 0.25, prof, 0)               # drop noise floor between degrees
    if not _enough(prof): return None
    T = C.shape[1]; tail = C[:, int(T * 0.9):].sum(axis=1).reshape(5, 24).sum(axis=0)
    out = _top(_hist_score(prof, int(tail.argmax()), arabic_only=arabic_only)); out["name"] = "chroma24"; return out

def est_basic_pitch(path, arabic_only=True):
    try:
        if os.environ.get("BEATBOT_BASIC_PITCH") != "1": return None   # opt-in, unverified
        from basic_pitch.inference import predict
        _, _, ev = predict(path)
        midi = [e[2] for e in ev]
        if len(midi) < 10: return None
        h = np.zeros(24)
        for p in midi: h[int(round(p)) * 2 % 24] += 1
        out = _top(_hist_score(h, arabic_only=arabic_only)); out["name"] = "basic_pitch"; return out
    except Exception:
        return None

def consensus(ests, arabic_only=True):
    """Agreement on tonic AND on scale pitch-class set (names of look-alike maqamat can differ).
    Refuses/flags non-Arabic labels, narrow ties, and low-confidence estimates."""
    ests = [e for e in ests if e]
    if not ests: return {"status": "no_estimate", "confidence": "low", "estimators": []}
    if arabic_only:
        non_ar = [e for e in ests if not MQ.is_arabic_maqam(e.get("maqam"))]
        if non_ar and len(non_ar) == len(ests):
            return {"status": "refused_non_arabic", "confidence": "low", "estimators": ests,
                    "reason_ar": "النتيجة طلعت سلم غربي مش مقام عربي، محتاج تأكيد المقام بنفسك."}
        ests = [e for e in ests if MQ.is_arabic_maqam(e.get("maqam"))]
        if not ests:
            return {"status": "refused_non_arabic", "confidence": "low", "estimators": []}
    if len(ests) == 1:
        e0 = ests[0]
        if e0.get("tied") and e0.get("margin", 0.0) < 0.025:
            return {"status": "tie", "confidence": "low", "tied": True,
                    "tied_candidates": e0.get("tied_candidates", []), "estimators": ests,
                    "reason_ar": "في تعادل بين أكتر من مقام قريبين من بعض، مش هجزم قبل ما تأكد."}
        if e0.get("score", 0.0) < 0.30:
            return {"status": "low_confidence", "confidence": "low", "estimators": ests,
                    "reason_ar": "الأدلة الصوتية ضعيفة، مش متأكد من المقام."}
        return {"status": "single", "maqam": e0["maqam"], "root": e0["root"],
                "confidence": e0.get("confidence", "low"), "estimators": ests}
    def key(e): return (e["root"], tuple(MQ.MAQAMAT[e["maqam"]]))
    from collections import Counter
    # If one estimator has a clear untied winner and another estimator tied with that
    # exact winner among its tied_candidates, let the clear estimator break the tie.
    clear = [x for x in ests if not x.get("tied") and x.get("score", 0.0) >= 0.7]
    if clear and len(ests) >= 2:
        best_clear = max(clear, key=lambda x: (x.get("score", 0.0), x.get("margin", 0.0)))
        bk = key(best_clear)
        for x in ests:
            if x is not best_clear and x.get("tied"):
                cand_keys = {(rt, tuple(MQ.MAQAMAT[nm])) for nm, rt, _ in x.get("tied_candidates", []) if nm in MQ.MAQAMAT}
                if bk in cand_keys:
                    x["maqam"] = best_clear["maqam"]
                    x["root"] = best_clear["root"]
                    x["tie_broken_by"] = best_clear["name"]
    cnt = Counter(key(e) for e in ests); (k, c), = cnt.most_common(1)
    if c >= 2:
        agreeing = [x for x in ests if key(x) == k]
        e = agreeing[0]
        # Ambiguous tie across all agreeing estimators (e.g. rast/mahur/nairuz 3-way tie)
        if all(x.get("tied") and x.get("margin", 0.0) < 0.025 for x in agreeing):
            return {"status": "tie", "confidence": "low", "tied": True,
                    "tied_candidates": e.get("tied_candidates", []),
                    "tonic_votes": dict(Counter(x["root"] for x in ests)),
                    "estimators": ests,
                    "reason_ar": "المقدرات متعادلة بين أكتر من مقام، راجع واختار المقام الصح."}
        if max(x.get("score", 0.0) for x in agreeing) < 0.30:
            return {"status": "low_confidence", "confidence": "low", "estimators": ests,
                    "reason_ar": "نسبة التطابق قليلة، محتاج تأكيد المقام بنفسك."}
        confs = [x.get("confidence", "medium") for x in agreeing]
        conf = "high" if "high" in confs else ("medium" if "medium" in confs else "low")
        return {"status": "agree" if c == len(ests) else "majority",
                "maqam": e["maqam"], "root": e["root"],
                "confidence": conf, "tied": any(x.get("tied") for x in agreeing),
                "tied_candidates": e.get("tied_candidates", []),
                "estimators": ests}
    return {"status": "disagree", "confidence": "low",
            "tonic_votes": dict(Counter(e["root"] for e in ests)), "estimators": ests,
            "reason_ar": "المقدّرات ما اتفقتش على المقام، محتاج تأكيدك."}

def analyze_vocal(path, emit=None, arabic_only=True):
    import librosa
    y, sr = librosa.load(path, sr=22050, mono=True)
    dur = len(y) / sr
    if dur < 6.0:
        return {"status": "too_short", "seconds": round(dur, 1), "confidence": "low", "estimators": []}
    if dur > 24.0:
        from .vocal_analyze import analyze_audio_fast
        res = analyze_audio_fast(path, emit=emit, arabic_only=arabic_only)
        return {
            "status": res["maqam_status"],
            "maqam": res["maqam"],
            "root": res["root"],
            "confidence": res["maqam_confidence"],
            "tied": res["tied"],
            "tied_candidates": res["tied_candidates"],
            "bpm": res["bpm"],
            "duration_s": res["duration_s"],
            "sections": res["sections"],
            "estimators": res["estimators"],
            "chunks_analyzed": res["chunks_analyzed"],
            "reason_ar": (res["warnings"][0] if res["warnings"] else None),
        }
    f0 = M.track_pitch(y, sr)
    voiced_f0 = f0[~np.isnan(f0)]
    cents = 0.0
    if len(voiced_f0) >= 30:
        m = M._hz_to_midi(voiced_f0)
        dev = (m * 2.0) % 1.0
        o = float(np.angle(np.mean(np.exp(2j * np.pi * dev))) / (2 * np.pi) * 50.0)
        alt = o + 50.0 if o <= 0 else o - 50.0
        def _fit(c):
            pitches = [round(v * 2) / 2 for v in (m - c / 100.0)]
            top = M.detect_maqam_from_notes(pitches)
            return top[0][2] if top else -9.0
        cents = float(alt if _fit(alt) > _fit(o) + 0.02 else o)
    return consensus([est_pyin(y, sr, f0=f0, cents=cents, arabic_only=arabic_only),
                      est_chroma(y, sr, cents=cents, arabic_only=arabic_only),
                      est_basic_pitch(path, arabic_only=arabic_only)],
                     arabic_only=arabic_only)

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
