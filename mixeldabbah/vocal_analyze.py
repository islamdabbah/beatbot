"""Fast, chunked vocal/audio analyzer with caching and progress reporting.

Computes tempo (BPM), duration, vocal energy sections, global tuning offset,
and maqam consensus in a SINGLE pitch-tracking pass per active window, so
4+ minute songs finish quickly without timing out and never steal tempo/key
from an unrelated reference song.
"""
import hashlib
import json
import os
import tempfile
import numpy as np

_MEM_CACHE = {}


def _cache_key(path, arabic_only):
    st = os.stat(path)
    raw = f"{os.path.abspath(path)}|{st.st_size}|{st.st_mtime_ns}|{int(bool(arabic_only))}|v1"
    return hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()


def _cache_path(key):
    d = os.path.join(tempfile.gettempdir(), "beatbot_analysis_cache")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, f"{key}.json")


def estimate_tempo(y, sr):
    """Estimate BPM from audio onset envelope, normalized to [60, 170] BPM.
    Returns int BPM or None when audio is near-silent or has too few onsets."""
    import librosa
    y = np.asarray(y, dtype=np.float32)
    if len(y) < sr * 2 or float(np.sqrt(np.mean(y ** 2))) < 1e-4:
        return None
    try:
        win = min(len(y), int(sr * 45))
        onset_env = librosa.onset.onset_strength(y=y[:win], sr=sr)
        if len(onset_env) < 8 or float(np.max(onset_env)) <= 1e-6:
            return None
        tempo, _ = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr)
        bpm = float(np.atleast_1d(tempo)[0])
        if not np.isfinite(bpm) or bpm <= 0:
            return None
        while bpm < 60.0:
            bpm *= 2.0
        while bpm > 170.0:
            bpm /= 2.0
        return int(round(bpm))
    except Exception:
        return None


def select_active_chunks(y, sr, chunk_sec=10.0, max_chunks=4):
    """Pick evenly distributed voiced/active (start, end) sample windows.
    Always includes the final active region so the closing qarar cadence is seen."""
    n = len(y)
    win = int(chunk_sec * sr)
    if n <= int(24.0 * sr) or win >= n:
        return [(0, n)]
    step = max(win // 2, (n - win) // max(1, max_chunks - 1))
    candidates = []
    pos = 0
    while pos + win <= n:
        seg = y[pos:pos + win]
        rms = float(np.sqrt(np.mean(seg ** 2)))
        candidates.append((pos, pos + win, rms))
        pos += step
    if not candidates or candidates[-1][1] < n:
        seg = y[max(0, n - win):n]
        candidates.append((max(0, n - win), n, float(np.sqrt(np.mean(seg ** 2)))))
    if len(candidates) <= max_chunks:
        return [(a, b) for a, b, _ in candidates]
    # Keep first active, last active (qarar), and highest-energy middle windows
    chosen = [candidates[0], candidates[-1]]
    middle = sorted(candidates[1:-1], key=lambda c: -c[2])[: max_chunks - 2]
    chosen.extend(middle)
    chosen.sort(key=lambda c: c[0])
    # Deduplicate overlapping identical ranges
    out = []
    for a, b, _ in chosen:
        if not out or a >= out[-1][0] + sr * 2:
            out.append((a, b))
    return out


def analyze_vocal_structure(y, sr, bpm=None):
    """Segment audio into musical sections (intro/verse/chorus/break/outro) with
    bar counts summing to the audio's actual duration."""
    dur = float(len(y) / sr) if sr > 0 else 0.0
    bpm_eff = float(bpm) if bpm and bpm > 0 else 96.0
    bar_sec = 4.0 * 60.0 / bpm_eff
    total_bars = max(8, int(round(dur / bar_sec)))
    if dur < 1.0:
        return {"duration_s": round(dur, 2), "total_bars": total_bars, "sections": [("verse", total_bars, 0.8)]}

    hop = max(1, int(0.5 * sr))
    rms = np.array([
        float(np.sqrt(np.mean(y[i:i + hop] ** 2)))
        for i in range(0, len(y), hop)
    ], dtype=np.float32)
    med = float(np.median(rms[rms > 1e-4])) if np.any(rms > 1e-4) else 0.01
    quiet_th = med * 0.25
    high_th = med * 1.15

    # Classify each ~2s block
    block_frames = max(1, int(round(bar_sec / 0.5)))
    raw = []
    for i in range(0, len(rms), block_frames):
        blk = rms[i:i + block_frames]
        e = float(np.mean(blk)) if len(blk) else 0.0
        if e < quiet_th:
            kind = "break"
        elif e >= high_th:
            kind = "chorus"
        else:
            kind = "verse"
        raw.append((kind, e))
    if raw:
        if raw[0][0] == "break":
            raw[0] = ("intro", raw[0][1])
        if len(raw) > 1 and raw[-1][0] == "break":
            raw[-1] = ("outro", raw[-1][1])

    # Merge consecutive blocks of same kind, normalize bar counts to total_bars
    merged = []
    for kind, e in raw:
        if merged and merged[-1][0] == kind:
            merged[-1][1] += 1
            merged[-1][2].append(e)
        else:
            merged.append([kind, 1, [e]])
    n_blocks = max(1, sum(m[1] for m in merged))
    sections = []
    assigned = 0
    for idx, (kind, cnt, es) in enumerate(merged):
        if idx == len(merged) - 1:
            bars = max(2, total_bars - assigned)
        else:
            bars = max(2, int(round(total_bars * cnt / n_blocks)))
            if assigned + bars >= total_bars:
                bars = max(1, total_bars - assigned - (len(merged) - 1 - idx))
        assigned += bars
        energy = round(float(np.mean(es)) / (med + 1e-9), 2)
        sections.append({"kind": kind, "bars": bars, "energy": min(1.5, max(0.3, energy))})
    # Fix total sum if rounding drifted on the last entry
    diff = total_bars - sum(s["bars"] for s in sections)
    if diff != 0 and sections:
        sections[-1]["bars"] = max(1, sections[-1]["bars"] + diff)
    return {"duration_s": round(dur, 2), "total_bars": total_bars, "sections": sections}


def analyze_audio_fast(path, emit=None, arabic_only=True, use_cache=True):
    """Single-pass chunked analysis of a vocal or full-track file.
    Returns dict with maqam, root, bpm, duration_s, sections, confidence, ties, warnings."""
    say = emit or (lambda m: None)
    key = None
    if use_cache and os.path.isfile(path):
        try:
            key = _cache_key(path, arabic_only)
            if key in _MEM_CACHE:
                return dict(_MEM_CACHE[key], cached=True)
            cp = _cache_path(key)
            if os.path.isfile(cp):
                with open(cp, encoding="utf-8") as fh:
                    data = json.load(fh)
                _MEM_CACHE[key] = data
                return dict(data, cached=True)
        except Exception:
            key = None

    import librosa
    from . import maqam_gate as G, master_analyzer as M

    y, sr = librosa.load(path, sr=22050, mono=True)
    dur = float(len(y) / sr)
    bpm = estimate_tempo(y, sr)
    struct = analyze_vocal_structure(y, sr, bpm=bpm)

    if dur < 6.0:
        out = {
            "duration_s": round(dur, 2),
            "bpm": bpm,
            "bpm_source": "vocal" if bpm else None,
            "sections": struct["sections"],
            "total_bars": struct["total_bars"],
            "global_tuning_cents": 0.0,
            "maqam": None,
            "root": None,
            "maqam_status": "too_short",
            "maqam_confidence": "low",
            "ok_maqam": False,
            "tied": False,
            "tied_candidates": [],
            "warnings": ["المقطع الصوتي أقصر من 6 ثواني، مش كفاية لتحديد المقام بثقة."],
            "chunks_analyzed": 1,
            "estimators": [],
            "vocal_notes_count": 0,
        }
        return out

    chunks = select_active_chunks(y, sr)
    n_chunks = len(chunks)
    pyin_hist = np.zeros(24, dtype=float)
    chroma_hist = np.zeros(24, dtype=float)
    all_f0_midi = []
    tail_pyin_end = None
    tail_chroma_end = None

    for idx, (a, b) in enumerate(chunks, 1):
        say(f"بحلل المقطع {idx} من {n_chunks}…")
        seg = y[a:b]
        f0, voiced, prob = librosa.pyin(
            seg, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C7"),
            sr=sr, frame_length=2048, hop_length=768,
        )
        f0 = np.where(voiced & (prob > 0.6), f0, np.nan)
        voiced_f0 = f0[~np.isnan(f0)]
        if len(voiced_f0):
            all_f0_midi.append(M._hz_to_midi(voiced_f0))
        C = np.abs(librosa.cqt(seg, sr=sr, fmin=librosa.note_to_hz("C2"),
                               n_bins=24 * 5, bins_per_octave=24)) ** 2
        prof = C.sum(axis=1).reshape(5, 24).sum(axis=0)
        if prof.sum() > 0:
            chroma_hist += prof
            if idx == n_chunks:
                T = C.shape[1]
                tail_c = C[:, int(T * 0.85):].sum(axis=1).reshape(5, 24).sum(axis=0)
                tail_chroma_end = int(tail_c.argmax())

    # Global tuning offset computed ONCE from all voiced f0 frames
    flat_midi = np.concatenate(all_f0_midi) if all_f0_midi else np.array([], dtype=float)
    cents = 0.0
    if len(flat_midi) >= 30:
        dev = (flat_midi * 2.0) % 1.0
        o = float(np.angle(np.mean(np.exp(2j * np.pi * dev))) / (2 * np.pi) * 50.0)
        alt = o + 50.0 if o <= 0 else o - 50.0
        def _fit(c):
            pitches = [round(v * 2) / 2 for v in (flat_midi - c / 100.0)]
            top = M.detect_maqam_from_notes(pitches)
            return top[0][2] if top else -9.0
        cents = float(alt if _fit(alt) > _fit(o) + 0.02 else o)

    corrected_midi = flat_midi - cents / 100.0 if len(flat_midi) else flat_midi
    for v in corrected_midi:
        pyin_hist[int(round(v * 2)) % 24] += 1.0

    ests = []
    if len(corrected_midi) >= 200 and G._enough(pyin_hist):
        tail = corrected_midi[-max(10, len(corrected_midi) // 15):]
        tail_pyin_end = int(np.bincount([int(round(v * 2)) % 24 for v in tail]).argmax())
        e_p = G._top(G._hist_score(pyin_hist, tail_pyin_end, arabic_only=arabic_only))
        e_p["name"] = "pyin"
        e_p["frames"] = int(len(corrected_midi))
        ests.append(e_p)

    if chroma_hist.sum() > 0:
        # Re-bin chroma slightly using global tuning shift if significant (already ~half-bin)
        ch_norm = chroma_hist / chroma_hist.max()
        ch_clean = np.where(ch_norm > 0.25, ch_norm, 0.0)
        if G._enough(ch_clean):
            e_c = G._top(G._hist_score(ch_clean, tail_chroma_end, arabic_only=arabic_only))
            e_c["name"] = "chroma24"
            ests.append(e_c)

    cons = G.consensus(ests, arabic_only=arabic_only)
    status = cons.get("status", "no_estimate")
    ok_maqam = status in ("agree", "majority")
    warnings = []
    if cons.get("reason_ar") and not ok_maqam:
        warnings.append(cons["reason_ar"])
    if cons.get("tied"):
        warnings.append("في تشابه قريب بين أكتر من مقام؛ يفضّل تأكيد المقام بنفسك.")
    if bpm is None:
        warnings.append("ماقدرتش أحدد السرعة بثقة من التسجيل.")

    out = {
        "duration_s": round(dur, 2),
        "bpm": bpm,
        "bpm_source": "vocal" if bpm else None,
        "sections": struct["sections"],
        "total_bars": struct["total_bars"],
        "global_tuning_cents": round(cents, 1),
        "maqam": cons.get("maqam"),
        "root": cons.get("root"),
        "maqam_status": status,
        "maqam_confidence": cons.get("confidence", "low" if not ok_maqam else "medium"),
        "ok_maqam": ok_maqam,
        "tied": bool(cons.get("tied", False)),
        "tied_candidates": cons.get("tied_candidates", []),
        "warnings": warnings,
        "chunks_analyzed": n_chunks,
        "estimators": ests,
        "vocal_notes_count": int(len(corrected_midi)),
    }
    if key:
        try:
            _MEM_CACHE[key] = out
            with open(_cache_path(key), "w", encoding="utf-8") as fh:
                json.dump(out, fh, ensure_ascii=False)
        except Exception:
            pass
    return out
