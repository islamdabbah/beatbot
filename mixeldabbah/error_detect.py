"""Error detection for the 'precise listening' layer. Each detector returns issues
{kind, severity, t (seconds) or None, detail_ar, detail_en, fixable} and a reliability note.
What is reliable (see reliability()): clipping, level/loudness, DC offset, silence, stereo phase.
What is only indicative: off-maqam notes (needs a clean MONOPHONIC line; on a full mix pYIN
guesses), timing drift (needs steady-tempo percussive material; rubato or free rhythm gives
false alarms; skipped for Quran/free content)."""
import numpy as np

def _issue(kind, sev, t, ar, en, fixable=False):
    return {"kind": kind, "severity": sev, "t": None if t is None else round(float(t), 2),
            "detail_ar": ar, "detail_en": en, "fixable": fixable}

def detect_clipping(y, sr, min_run=3, thresh=0.999):
    hit = np.abs(y) >= thresh
    runs, i, n = [], 0, len(y)
    while i < n:
        if hit[i]:
            j = i
            while j < n and hit[j]: j += 1
            if j - i >= min_run: runs.append(i / sr)
            i = j
        else:
            i += 1
    if not runs: return []
    sev = "high" if len(runs) > 20 else "medium"
    return [_issue("clipping", sev, runs[0], f"فيه {len(runs)} موضع كليبينج (أولها عند {runs[0]:.1f} ث). الكليبينج مش بيتصلح بالجين، لازم تسجيل أنضف أو تقليل المستوى قبل المصدر.",
                   f"{len(runs)} clipped passages (first at {runs[0]:.1f}s). Gain cannot repair clipping.", False)]

def detect_levels(y, sr, stereo=None):
    out = []
    peak = float(np.max(np.abs(y)) + 1e-12); pdb = 20 * np.log10(peak)
    rms = float(np.sqrt(np.mean(y ** 2)) + 1e-12); rdb = 20 * np.log10(rms)
    lufs = None
    try:
        import pyloudnorm as pyln
        lufs = float(pyln.Meter(sr).integrated_loudness(y.astype(np.float64)))
    except Exception:
        pass
    if pdb < -12: out.append(_issue("level_low", "medium", None, f"المستوى واطي (بيك {pdb:.1f} dBFS).", f"Peak only {pdb:.1f} dBFS.", True))
    if lufs is not None and np.isfinite(lufs) and lufs < -26: out.append(_issue("level_low", "medium", None, f"الصوت واطي ({lufs:.1f} LUFS).", f"Quiet: {lufs:.1f} LUFS.", True))
    if lufs is not None and np.isfinite(lufs) and lufs > -8: out.append(_issue("level_high", "medium", None, f"الصوت عالي أوي ({lufs:.1f} LUFS) وغالبا مضغوط زيادة.", f"Very loud: {lufs:.1f} LUFS.", True))
    dc = float(abs(np.mean(y)))
    if dc > 0.01: out.append(_issue("dc_offset", "low", None, f"فيه DC offset ({dc:.3f}).", f"DC offset {dc:.3f}.", True))
    # long silence inside the file
    frame = int(sr * 0.5); e = [np.sqrt(np.mean(y[i:i + frame] ** 2)) for i in range(0, max(1, len(y) - frame), frame)]
    quiet = [i * 0.5 for i, v in enumerate(e) if 20 * np.log10(v + 1e-12) < -60]
    if len(quiet) >= 4 and 0 < quiet[0] < len(y) / sr - 2: out.append(_issue("silence_gap", "low", quiet[0], f"فيه سكتة طويلة عند {quiet[0]:.1f} ث.", f"Long silence at {quiet[0]:.1f}s.", False))
    if stereo is not None and stereo.ndim == 2 and stereo.shape[1] == 2:
        l, r = stereo[:, 0], stereo[:, 1]
        c = float(np.corrcoef(l, r)[0, 1]) if np.std(l) > 0 and np.std(r) > 0 else 1.0
        if c < -0.2: out.append(_issue("phase", "high", None, f"الشمال واليمين عكس بعض (ارتباط {c:.2f}): هيختفي في المونو.", f"Channels out of phase (corr {c:.2f}).", True))
    return out, {"peak_db": round(pdb, 1), "rms_db": round(rdb, 1), "lufs": None if lufs is None or not np.isfinite(lufs) else round(lufs, 1)}

def detect_off_maqam(y, sr, maqam, root, tol=35, min_ms=120):
    """Per-note deviation vs the nearest maqam degree, with times. Indicative on a monophonic line."""
    from . import master_analyzer as M
    f0 = M.track_pitch(y, sr)
    hop = 512 / sr
    midi = np.where(np.isnan(f0), np.nan, M._hz_to_midi(np.where(np.isnan(f0), 440.0, f0)))
    cents = M.global_tuning_cents(y, sr)
    pcs = M.maqam_pcs24(maqam, root)
    notes, i, n = [], 0, len(midi)
    while i < n:
        if np.isnan(midi[i]): i += 1; continue
        j = i
        while j + 1 < n and not np.isnan(midi[j + 1]) and abs(midi[j + 1] - midi[i]) < 0.7: j += 1
        if (j - i + 1) * hop * 1000 >= min_ms:
            notes.append((i * hop, float(np.median(midi[i:j + 1])) - cents / 100.0))
        i = j + 1
    issues = []
    for t, m in notes:
        d = M._nearest_degree_cents(m, pcs)
        if abs(d) > tol:
            issues.append(_issue("off_maqam", "medium", t, f"نوتة خارج المقام عند {t:.1f} ث ({d:+.0f} سنت من أقرب درجة).",
                                 f"Note out of maqam at {t:.1f}s ({d:+.0f} cents from nearest degree).", True))
    return issues[:30], {"notes": len(notes), "n_off": len(issues), "reliable": len(notes) >= 12}

def detect_timing(y, sr, tol_ms=35):
    """Onset deviation from a fitted beat grid + drift slope. Only meaningful for steady tempo."""
    import librosa
    on = librosa.onset.onset_detect(y=y, sr=sr, units="time", backtrack=False)
    if len(on) < 8: return [], {"reliable": False, "why": "too few onsets"}
    ioi = np.diff(on); ioi = ioi[(ioi > 0.12) & (ioi < 2.0)]
    if len(ioi) < 6: return [], {"reliable": False, "why": "no steady pulse"}
    per = float(np.median(ioi))
    k = np.concatenate([[0], np.cumsum(np.maximum(1, np.round(np.diff(on) / per)))])
    A = np.vstack([k, np.ones_like(k)]).T
    per, o0 = np.linalg.lstsq(A, on, rcond=None)[0]
    resid = on - (per * k + o0)
    sd = float(np.std(resid) * 1000)
    h = len(ioi) // 2
    p1, p2 = float(np.median(ioi[:h])), float(np.median(ioi[h:]))
    span_min = max(1e-6, (on[-1] - on[0]) / 60.0 / 2)
    drift = float((p2 - p1) / p1 * 60000 / 2 * (1 / max(span_min, 1e-6)) * span_min) if False else float((p2 - p1) * 1000 * (len(ioi) / 2) / ((on[-1] - on[0]) / 60.0))
    issues = []
    reliable = sd < 80
    if reliable and abs(drift) > 80: issues.append(_issue("tempo_drift", "medium", None, f"الإيقاع بيجري/بيتأخر ~{drift:+.0f} ms في الدقيقة.", f"Tempo drift about {drift:+.0f} ms/min.", False))
    if reliable:
        late = [(float(t), float(r) * 1000) for t, r in zip(on, resid) if abs(r) * 1000 > tol_ms * 1.5]
        if late: issues.append(_issue("timing_off", "low", late[0][0], f"{len(late)} ضربة بعيدة عن الشبكة أكتر من {tol_ms * 1.5:.0f} ms (أولها {late[0][0]:.1f} ث).", f"{len(late)} hits >{tol_ms * 1.5:.0f} ms off grid.", True))
    return issues, {"reliable": reliable, "spread_ms": round(sd, 1), "drift_ms_per_min": round(drift, 1), "period_s": round(per, 3)}

def reliability():
    return {"clipping": "reliable", "levels_lufs_peak_dc_phase": "reliable",
            "off_maqam": "indicative: clean monophonic line only; low confidence if < 12 notes; on a full mix use separated stems",
            "timing": "indicative: steady-tempo percussive material only; skipped for free-rhythm content (e.g. Quran)",
            "not_detectable_here": ["wrong chord choice", "musically 'bad' phrasing", "distortion other than hard clipping", "noise vs wanted ambience", "vocal pitch intent (artistic bends)"]}

def analyze(path, maqam=None, root=None, content="music", checks=("clipping", "levels", "pitch", "timing")):
    import soundfile as sf
    raw, sr = sf.read(path, dtype="float32")
    y = raw if raw.ndim == 1 else raw.mean(axis=1)
    issues, info = [], {}
    if "clipping" in checks: issues += detect_clipping(y, sr)
    if "levels" in checks:
        i2, info["levels"] = detect_levels(y, sr, raw if raw.ndim == 2 else None); issues += i2
    if "pitch" in checks and maqam and root and content != "podcast":
        import librosa
        y22 = librosa.resample(y, orig_sr=sr, target_sr=22050) if sr != 22050 else y
        i3, info["pitch"] = detect_off_maqam(y22, 22050, maqam, root); issues += i3
    if "timing" in checks and content in ("music", "vocal"):
        import librosa
        y22 = librosa.resample(y, orig_sr=sr, target_sr=22050) if sr != 22050 else y
        i4, info["timing"] = detect_timing(y22, 22050); issues += i4
    elif "timing" in checks:
        info["timing"] = {"skipped": f"not for {content}"}
    order = {"high": 0, "medium": 1, "low": 2}
    issues.sort(key=lambda d: order[d["severity"]])
    return {"issues": issues, "info": info, "reliability": reliability()}
