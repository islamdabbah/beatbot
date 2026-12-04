"""Master-channel listener: stems -> per-instrument MIDI, maqam, range gaps,
out-of-maqam / out-of-tune detection, and a tune -> re-check loop.

HONEST STATUS (see docs):
- Stem separation uses Demucs htdemucs_6s (free, offline after first model
  download): drums, bass, vocals, guitar, piano, other. It does NOT know oud,
  qanun, ney, accordion, violin... those land in "other" (or are mixed into
  guitar/piano). Instrument picture/name is shown per stem class only.
- Pitch deviation is measured per stem with pYIN (monophonic tracker). On
  polyphonic stems (piano, other) it is a rough indicator, flagged "low".
- Maqam microtone targets are 24-TET quarter tones (0.5 semitone). Real
  performers use maqam-specific intonation, so a +-tolerance is applied.
- Real-DAW behaviour: a VST cannot be asked to re-record; the "re-check" loop
  analyses a new capture (a bounced region or a new loop) after the user tunes.
"""
import os
import subprocess
import sys
import tempfile
import numpy as np

from .maqam import MAQAMAT, NOTE_NAMES

STEM_INFO = {
    "vocals": ("Vocals", "صوت / غناء", "mic"),
    "bass": ("Bass", "باص", "bass"),
    "drums": ("Drums / percussion", "إيقاع / درامز", "drums"),
    "guitar": ("Guitar", "جيتار", "guitar"),
    "piano": ("Piano / keys", "بيانو / كيبورد", "piano"),
    "other": ("Other (oud, organ, strings, synths...)", "آلات أخرى (عود، أورج، وتريات...)", "other"),
}
# frequency bands (Hz) used for range-gap analysis
BANDS = [("sub", 20, 60), ("bass", 60, 250), ("low-mid", 250, 500),
         ("mid", 500, 2000), ("high-mid", 2000, 6000), ("air", 6000, 16000)]
BAND_AR = {"sub": "سب", "bass": "باص", "low-mid": "وسط واطي", "mid": "وسط",
           "high-mid": "وسط عالي", "air": "هوا/حدة"}

# ---------------------------------------------------------------- separation
def demucs_available():
    try:
        import demucs  # noqa
        return True
    except Exception:
        return False

def separate_stems(path, outdir, model="htdemucs_6s", segment=None):
    """Run Demucs. Returns {stem: wav_path}. Needs ~2-3 GB RAM. Weights are bundled
    in the installer (HF cache under <root>/models); a dev checkout downloads them
    once on first run. Raises RuntimeError with a clear reason on failure."""
    if not demucs_available():
        raise RuntimeError("demucs not installed (pip install demucs)")
    os.makedirs(outdir, exist_ok=True)
    # sys.executable, not "python3": on his machine the only python is the bundled payload one
    cmd = [sys.executable, "-m", "demucs", "-n", model, "-o", outdir, "--device", "cpu"]
    if segment:
        cmd += ["--segment", str(segment)]
    cmd.append(path)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("demucs failed: " + (r.stderr or "")[-300:])
    base = os.path.splitext(os.path.basename(path))[0]
    d = os.path.join(outdir, model, base)
    return {os.path.splitext(f)[0]: os.path.join(d, f)
            for f in sorted(os.listdir(d)) if f.endswith(".wav")}

# ---------------------------------------------------------------- pitch
def _load(path, sr=22050):
    import librosa
    y, _ = librosa.load(path, sr=sr, mono=True)
    return y, sr

def track_pitch(y, sr, fmin="C2", fmax="C7"):
    """Frame-wise f0 (Hz) with NaN for unvoiced, via pYIN."""
    import librosa
    f0, voiced, prob = librosa.pyin(y, fmin=librosa.note_to_hz(fmin),
                                    fmax=librosa.note_to_hz(fmax), sr=sr,
                                    frame_length=2048)
    f0 = np.where(voiced & (prob > 0.6), f0, np.nan)
    return f0

def _hz_to_midi(f):
    return 69 + 12 * np.log2(f / 440.0)

def _segment_notes(midi_f, min_frames=4, jump=0.7):
    """Group continuous voiced frames into notes; returns list of (median_midi, n_frames)."""
    notes, cur = [], []
    for v in midi_f:
        if np.isnan(v):
            if len(cur) >= min_frames:
                notes.append((float(np.median(cur)), len(cur)))
            cur = []
        elif cur and abs(v - np.median(cur)) > jump:
            if len(cur) >= min_frames:
                notes.append((float(np.median(cur)), len(cur)))
            cur = [v]
        else:
            cur.append(v)
    if len(cur) >= min_frames:
        notes.append((float(np.median(cur)), len(cur)))
    return notes

def global_tuning_cents(y, sr):
    """Offset of the recording vs A=440 in cents (range -50..+50).
    librosa.estimate_tuning assumes 12-TET and was measured returning -49 cents on a clean rast
    melody (quarter-tones confuse it). So: take the offset on the 24-TET grid (ambiguous by 50 cents),
    then pick between the two candidates (o, o -/+ 50) by which one makes the pitches fit a maqam best."""
    f0 = track_pitch(y, sr)
    f0 = f0[~np.isnan(f0)]
    if len(f0) < 30:
        return 0.0
    m = _hz_to_midi(f0)
    dev = (m * 2.0) % 1.0
    o = float(np.angle(np.mean(np.exp(2j * np.pi * dev))) / (2 * np.pi) * 50.0)     # -25..25
    alt = o + 50.0 if o <= 0 else o - 50.0
    def fit(c):
        pitches = [round(v * 2) / 2 for v in (m - c / 100.0)]
        top = detect_maqam_from_notes(pitches)
        return top[0][2] if top else -9
    return float(alt if fit(alt) > fit(o) + 0.02 else o)

# ---------------------------------------------------------------- maqam
def maqam_pcs24(maqam, root):
    """Allowed quarter-tone pitch classes (0..23) for maqam on root note name."""
    r = NOTE_NAMES.index(root) if isinstance(root, str) else int(root)
    return sorted({(int(round(iv * 2)) + r * 2) % 24 for iv in MAQAMAT[maqam]})

def _nearest_degree_cents(midi_val, pcs24):
    """Signed cents from the closest allowed scale degree."""
    pos = (midi_val % 12) * 2  # in quarter-tone units, 0..24
    best = None
    for pc in pcs24:
        for k in (pc - 24, pc, pc + 24):
            d = (pos - k) * 50.0
            if best is None or abs(d) < abs(best):
                best = d
    return best

def detect_maqam_from_notes(midi_values, arabic_only=True):
    from .analysis import detect_maqam
    if not midi_values:
        return []
    # quarter-tone rounding keeps microtones in the histogram
    return detect_maqam([round(v * 2) / 2 for v in midi_values], top=3, arabic_only=arabic_only)

# ---------------------------------------------------------------- analysis
def analyze_stem(path, maqam, root, global_cents=0.0, tol_ok=20, tol_off=35):
    """Per-stem report: note count, median deviation, out-of-scale notes.
    Deviation is measured against the nearest maqam degree after removing the
    recording's global tuning offset."""
    y, sr = _load(path)
    if len(y) == 0 or float(np.sqrt(np.mean(y ** 2))) < 1e-4:
        return {"silent": True}
    f0 = track_pitch(y, sr)
    midi_f = _hz_to_midi(f0) - global_cents / 100.0
    notes = _segment_notes(midi_f)
    pcs = maqam_pcs24(maqam, root)
    devs, out_of_scale = [], []
    for m, n in notes:
        d = _nearest_degree_cents(m, pcs)
        devs.append(d)
    # a note whose nearest degree is >tol_off away is "outside the maqam"
    for (m, n), d in zip(notes, devs):
        if abs(d) > tol_off:
            out_of_scale.append({"midi": round(m, 2), "cents_from_nearest_degree": round(d, 1)})
    med = float(np.median(devs)) if devs else 0.0
    spread = float(np.std(devs)) if devs else 0.0
    return {"silent": False, "notes": len(notes), "median_cents": round(med, 1),
            "spread_cents": round(spread, 1),
            "pct_in_maqam": round(100.0 * (1 - len(out_of_scale) / max(1, len(notes))), 1),
            "out_of_maqam": out_of_scale[:20], "n_out": len(out_of_scale),
            "confidence": "high" if len(notes) >= 12 else "low"}

def tuning_verdict(rep, thresh=12.0):
    """Advice for one stem from analyze_stem(). Returns (status, message_en, message_ar)."""
    if rep.get("silent"):
        return "silent", "no signal", "مفيش صوت"
    if rep["notes"] < 4:
        return "unknown", "too few pitched notes to judge", "نغمات قليلة مش كفاية للحكم"
    m = rep["median_cents"]
    if abs(m) <= thresh and rep["spread_cents"] <= 25:
        return "ok", "in tune", "مضبوطة"
    if abs(m) > thresh:
        d_en = "sharp" if m > 0 else "flat"
        d_ar = "عالية" if m > 0 else "واطية"
        return "tune", f"{abs(m):.0f} cents {d_en}: tune {'down' if m > 0 else 'up'}", \
            f"{abs(m):.0f} سنت {d_ar}: {'نزّلها' if m > 0 else 'ارفعها'}"
    return "unstable", "pitch wanders (spread %.0f cents)" % rep["spread_cents"], \
        "النغمة مش ثابتة (تذبذب %.0f سنت)" % rep["spread_cents"]

def recheck(before, after, thresh=12.0):
    """Compare two analyze_stem() reports for the same instrument after the
    user tuned it. Returns 'right' / 'better but not right' / 'not right'."""
    sb, _, _ = tuning_verdict(before, thresh)
    sa, _, _ = tuning_verdict(after, thresh)
    if sa == "ok":
        return "right", "تمام، مضبوطة دلوقتي", "right, in tune now"
    if sb in ("tune", "unstable") and abs(after.get("median_cents", 99)) < abs(before.get("median_cents", 0)):
        return "better", "أحسن لكن لسه مش مظبوطة", "better but still not right"
    return "wrong", "لسه مش مظبوطة", "not right"

# ---------------------------------------------------------------- range gaps
def band_energy(y, sr):
    S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    f = np.fft.rfftfreq(len(y), 1.0 / sr)
    tot = S.sum() + 1e-12
    return {n: float(S[(f >= lo) & (f < hi)].sum() / tot) for n, lo, hi in BANDS}

# minimal healthy share of energy per band for a full-range mix (heuristic)
_MIN_BAND = {"sub": 0.002, "bass": 0.05, "low-mid": 0.05, "mid": 0.10, "high-mid": 0.01, "air": 0.001}

def range_gaps(mix_path):
    y, sr = _load(mix_path, sr=32000)
    be = band_energy(y, sr)
    gaps = [b for b, mn in _MIN_BAND.items() if be[b] < mn]
    return be, gaps

def missing_roles(stem_reports_rms, thresh=0.01):
    """Roles whose stem is near-silent -> candidates to fill."""
    return [s for s, r in stem_reports_rms.items() if r < thresh and s in ("bass", "drums", "piano", "guitar")]

def fill_gaps(maqam, root, style_id, roles, outdir, seed=7):
    """Generate MIDI for missing roles from the style template."""
    from .midi_engine import full_song_any, parts_to_midi
    parts, bpm, _ = full_song_any(maqam, root, style_id, seed=seed)
    want = {"bass": ("bass", "bass_808"), "drums": ("perc_kit", "drums", "perc_drum", "perc", "rhythm"),
            "piano": ("chords", "harmony"), "guitar": ("harmony", "chords")}
    pick = {}
    for r in roles:
        for k in want.get(r, ()):
            if k in parts:
                pick[k] = parts[k]
                break
    if not pick:
        return {}
    files = parts_to_midi(pick, bpm=bpm)
    os.makedirs(outdir, exist_ok=True)
    out = {}
    for name, mf in files.items():
        p = os.path.join(outdir, f"fill_{name}.mid")
        mf.save(p)
        out[name] = p
    return out

# ---------------------------------------------------------------- top level
def stem_to_midi(stem_path, out_mid):
    from .audio2midi import transcribe_to_file
    return transcribe_to_file(stem_path, out_mid)

def analyze_master(path, outdir, stems=None, style_id=None, do_midi=True, segment=None, emit=None):
    """Full pipeline. `stems` may be a {name: wav} dict (skips Demucs)."""
    os.makedirs(outdir, exist_ok=True)
    y, sr = _load(path)
    from .vocal_analyze import estimate_tempo, analyze_vocal_structure, select_active_chunks
    bpm = estimate_tempo(y, sr)
    struct = analyze_vocal_structure(y, sr, bpm=bpm)
    if stems is None:
        stems = separate_stems(path, os.path.join(outdir, "stems"), segment=segment)
    # Global reference offset = MEDIAN over the pitched stems (sampled via chunks on long tracks)
    offs = []
    for sn, sp in stems.items():
        if sn == "drums":
            continue
        yy, ss = _load(sp)
        if len(yy) and float(np.sqrt(np.mean(yy ** 2))) > 1e-3:
            a, b = select_active_chunks(yy, ss, chunk_sec=20.0, max_chunks=1)[0]
            offs.append(global_tuning_cents(yy[a:b], ss))
    gc = float(np.median(offs)) if offs else global_tuning_cents(y[:min(len(y), sr * 25)], sr)
    # maqam from melodic stems (vocals, other, guitar, piano, bass)
    all_notes = []
    for s in ("vocals", "other", "guitar", "piano", "lead"):
        if s in stems:
            yy, ss = _load(stems[s])
            chunks = select_active_chunks(yy, ss, chunk_sec=16.0, max_chunks=4)
            own = global_tuning_cents(yy[chunks[0][0]:chunks[0][1]], ss) / 100.0 if chunks else gc / 100.0
            for a, b in chunks:
                seg = yy[a:b]
                mf = _hz_to_midi(track_pitch(seg, ss))
                all_notes += [m for m, n in _segment_notes(mf - own)]
    if not all_notes:  # no stems named like that: use whole mix chunks
        for a, b in select_active_chunks(y, sr, chunk_sec=16.0, max_chunks=4):
            all_notes += [m for m, n in _segment_notes(_hz_to_midi(track_pitch(y[a:b], sr)) - gc / 100.0)]
    det = detect_maqam_from_notes(all_notes, arabic_only=True)
    tied = False
    if len(det) >= 2 and abs(det[0][2] - det[1][2]) < 0.04:
        pcs0 = set(maqam_pcs24(det[0][0], det[0][1]))
        pcs1 = set(maqam_pcs24(det[1][0], det[1][1]))
        # Relative modes (e.g. kurd/D vs ajam/A#) share identical pitch classes; break by start/end note.
        # Different pitch-class sets (e.g. rast/F vs mahur/F vs nairuz/F) stay flagged as a real tie.
        if pcs0 != pcs1:
            tied = True
        elif all_notes:
            end_pc = int(round(all_notes[-1] * 2)) % 24
            start_pc = int(round(all_notes[0] * 2)) % 24
            r0 = (NOTE_NAMES.index(det[0][1]) * 2) % 24
            r1 = (NOTE_NAMES.index(det[1][1]) * 2) % 24
            if r1 in (end_pc, start_pc) and r0 not in (end_pc, start_pc):
                det[0], det[1] = det[1], det[0]
    low_conf = not det or det[0][2] < 0.30
    maqam, root = (det[0][0], det[0][1]) if (det and not low_conf and not tied) else (None, None)
    report = {"global_tuning_cents": round(gc, 1), "maqam": maqam, "root": root,
              "bpm": bpm, "duration_s": struct["duration_s"], "sections": struct["sections"],
              "maqam_status": "tie" if tied else ("low_confidence" if low_conf else "ok"),
              "maqam_confidence": "low" if (tied or low_conf) else "medium",
              "ok_maqam": bool(maqam and root),
              "tied": tied,
              "maqam_candidates": det, "instruments": {}}
    rms = {}
    for name, p in stems.items():
        yy, _ = _load(p)
        rms[name] = float(np.sqrt(np.mean(yy ** 2))) if len(yy) else 0.0
        en, ar, icon = STEM_INFO.get(name, (name, name, "other"))
        entry = {"name_en": en, "name_ar": ar, "icon": icon, "rms": round(rms[name], 4)}
        if name != "drums" and maqam and root:
            rep = analyze_stem(p, maqam, root, gc)
            entry["analysis"] = rep
            entry["verdict"] = tuning_verdict(rep)
        if do_midi and name != "drums" and rms[name] > 0.005:
            mp = os.path.join(outdir, f"{name}.mid")
            try:
                stem_to_midi(p, mp)
                entry["midi"] = mp
            except Exception as e:
                entry["midi_error"] = str(e)[:120]
        report["instruments"][name] = entry
    be, gaps = range_gaps(path)
    report["band_energy"] = {k: round(v, 4) for k, v in be.items()}
    report["range_gaps"] = gaps
    miss = missing_roles(rms)
    report["missing_roles"] = miss
    if (miss or gaps) and maqam and root:
        from .dialect_detect import suggest_style
        sid = style_id or suggest_style(maqam, None)
        report["fill_style"] = sid
        report["fill_midi"] = fill_gaps(maqam, root, sid, miss or ["bass"], os.path.join(outdir, "fill"))
    return report

def format_report(rep, lang="ar"):
    mq_str = f"{rep['maqam']} على {rep['root']}" if rep.get("maqam") else "مش متأكد (تعادل أو أدلة ضعيفة)"
    bpm_str = f"، السرعة: {rep['bpm']} BPM" if rep.get("bpm") else ""
    L = [f"المقام: {mq_str}{bpm_str}  (انحراف التونة العام {rep['global_tuning_cents']} سنت)"]
    for name, e in rep["instruments"].items():
        v = e.get("verdict")
        L.append(f"- {e['name_ar']}: " + (v[2] if v else "—"))
    if rep["range_gaps"]:
        L.append("نقص في المدى: " + "، ".join(BAND_AR[g] for g in rep["range_gaps"]))
    if rep["missing_roles"]:
        L.append("آلات ناقصة: " + "، ".join(rep["missing_roles"]))
    return "\n".join(L)


# ---------------------------------------------------------------- automatic mode
# target loudness (RMS dBFS) per stem class relative to a balanced pop/oriental mix
_TARGET_DB = {"vocals": -18.0, "bass": -21.0, "drums": -20.0, "guitar": -26.0,
              "piano": -26.0, "other": -24.0}

def level_advice(stem_paths, tol_db=2.0):
    """Gain change (dB) per stem toward a rule-based balance. Heuristic targets,
    not a measured reference; user can override."""
    adv = {}
    for name, p in stem_paths.items():
        y, _ = _load(p)
        r = float(np.sqrt(np.mean(y ** 2))) if len(y) else 0.0
        if r < 1e-4:
            continue
        db = 20 * np.log10(r)
        tgt = _TARGET_DB.get(name, -24.0)
        g = tgt - db
        adv[name] = {"current_db": round(db, 1), "target_db": tgt,
                     "gain_db": round(g if abs(g) > tol_db else 0.0, 1)}
    return adv

def auto_tune_stem(path, out_path, cents):
    """Correct a stem's overall pitch offset (global shift of -cents).
    Limits: one shift for the whole stem, not per-note retuning; fine for a
    consistently sharp/flat instrument, not for a wandering singer."""
    import librosa, soundfile as sf
    y, sr = librosa.load(path, sr=None, mono=True)
    z = librosa.effects.pitch_shift(y, sr=sr, n_steps=-cents / 100.0)
    sf.write(out_path, z, sr)
    return out_path

def auto_master(path, outdir, stems=None, style_id=None, max_passes=2, tune_thresh=12.0):
    """Fully automatic: analyze -> auto-tune stems that need it -> re-verify ->
    auto-level -> write the corrected stems and a rebalanced mix + fill MIDI."""
    import soundfile as sf
    rep = analyze_master(path, outdir, stems=stems, style_id=style_id, do_midi=True)
    stem_paths = stems or {n: os.path.join(outdir, "stems", "htdemucs_6s",
                           os.path.splitext(os.path.basename(path))[0], n + ".wav")
                           for n in rep["instruments"]}
    fixed, log = {}, []
    for name, e in rep["instruments"].items():
        cur, an = stem_paths[name], e.get("analysis")
        if not an or an.get("silent"):
            fixed[name] = cur; continue
        for i in range(max_passes):
            st, _, _ = tuning_verdict(an, tune_thresh)
            if st != "tune":
                break
            out = os.path.join(outdir, f"{name}_tuned{i}.wav")
            auto_tune_stem(cur, out, an["median_cents"])
            new = analyze_stem(out, rep["maqam"], rep["root"], rep["global_tuning_cents"])
            log.append({"stem": name, "pass": i + 1, "before_cents": an["median_cents"],
                        "after_cents": new.get("median_cents"), "result": recheck(an, new)[2]})
            cur, an = out, new
        fixed[name] = cur
    adv = level_advice(fixed)
    mix = None
    for name, p in fixed.items():
        y, sr = sf.read(p)
        y = y if y.ndim == 1 else y.mean(axis=1)
        g = 10 ** (adv.get(name, {}).get("gain_db", 0.0) / 20)
        mix = y * g if mix is None else (mix[:len(y)] if len(mix) > len(y) else mix) + (y * g)[:len(mix)]
    peak = float(np.max(np.abs(mix))) + 1e-9 if mix is not None else 1.0
    if mix is not None and peak > 0.95:
        mix = mix * (0.95 / peak)
    outwav = os.path.join(outdir, "auto_mix.wav")
    if mix is not None:
        sf.write(outwav, mix, sr)
    rep["auto"] = {"tune_log": log, "levels": adv, "mix": outwav if mix is not None else None}
    return rep


# ---------------------------------------------------------------- hummed melody
def hum_to_midi(audio_path, out_mid, bpm=96):
    """Hummed/sung melody (voice message) -> monophonic MIDI + detected maqam.
    Quarter-tone notes are written as nearest semitone + pitch bend."""
    import mido
    y, sr = _load(audio_path)
    hop = 512
    f0 = track_pitch(y, sr)
    midi_f = _hz_to_midi(f0)
    notes, cur, start = [], [], None
    for i, v in enumerate(midi_f):
        if np.isnan(v) or (cur and abs(v - np.median(cur)) > 0.7):
            if len(cur) >= 4:
                notes.append((float(np.median(cur)), start, i))
            cur, start = ([], None) if np.isnan(v) else ([v], i)
        else:
            if not cur:
                start = i
            cur.append(v)
    if len(cur) >= 4:
        notes.append((float(np.median(cur)), start, len(midi_f)))
    if not notes:
        raise RuntimeError("no pitched notes found in the recording")
    tpb, sec_per_tick = 480, 60.0 / bpm / 480
    mid = mido.MidiFile(ticks_per_beat=tpb)
    tr = mido.MidiTrack(); mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
    last = 0
    for m, a, b in notes:
        t0 = int(a * hop / sr / sec_per_tick); t1 = int(b * hop / sr / sec_per_tick)
        base = int(round(m)); bend = int(round((m - base) * 4096))
        tr.append(mido.Message("pitchwheel", pitch=bend, time=max(0, t0 - last)))
        tr.append(mido.Message("note_on", note=base, velocity=90, time=0))
        tr.append(mido.Message("note_off", note=base, velocity=0, time=max(1, t1 - t0)))
        last = t1
    mid.save(out_mid)
    return out_mid, [round(m * 2) / 2 for m, _, _ in notes], detect_maqam_from_notes([m for m, _, _ in notes])
