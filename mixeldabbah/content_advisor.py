"""Listens to the loaded audio and RECOMMENDS modes. He still picks.
Heuristic classes: sung_vocal / speech / music_full / unclear. Never silent-confident:
returns confidence + the measured features, and 'unclear' asks him instead of guessing.
Quran vs podcast vs plain speech is NOT separable by these features: speech -> asks which one."""
import numpy as np, librosa

def features(path):
    y, sr = librosa.load(path, sr=22050, mono=True, duration=60)
    if len(y) < sr * 3: return None
    f0, vf, _ = librosa.pyin(y, fmin=70, fmax=800, sr=sr, frame_length=2048)
    hop = 512; fps = sr / hop
    voiced = vf & ~np.isnan(f0)
    st = np.where(voiced, 12 * np.log2(np.where(voiced, f0, 1) / 55.0), np.nan)
    # voiced runs
    runs, c = [], 0
    for v in voiced:
        if v: c += 1
        elif c: runs.append(c); c = 0
    if c: runs.append(c)
    runs_s = np.array(runs) / fps if runs else np.array([0.0])
    # sustained stable segments: windows of 0.3 s with pitch range < 1 semitone
    w = int(0.3 * fps); stable = tot = 0
    for i in range(0, len(st) - w, w // 2):
        seg = st[i:i + w]
        if np.sum(~np.isnan(seg)) > 0.8 * w:
            tot += 1; stable += (np.nanmax(seg) - np.nanmin(seg)) < 1.0
    ch = librosa.feature.chroma_cqt(y=y, sr=sr)
    poly = float(np.mean(np.sort(ch, axis=0)[-3:].sum(0) / (ch.sum(0) + 1e-9)))  # <0.6 => many pitch classes active
    flat = float(np.median(librosa.feature.spectral_flatness(y=y)))
    perc = float(np.mean(librosa.onset.onset_strength(y=y, sr=sr)))
    return dict(voiced_ratio=float(voiced.mean()), median_run_s=float(np.median(runs_s)),
                stable_frac=float(stable / tot) if tot else 0.0, n_windows=tot,
                top3_chroma=poly, onset_mean=perc, flatness=flat, dur_s=len(y) / sr)

def classify(path):
    ft = features(path)
    if ft is None: return dict(kind="unclear", confidence=0.0, reason="too_short", features=None)
    if ft["flatness"] > 0.3:
        kind, conf = "unclear", 0.2
    elif ft["top3_chroma"] < 0.62:
        kind, conf = "music_full", 0.6
    elif ft["voiced_ratio"] > 0.25 and ft["stable_frac"] >= 0.4:
        kind, conf = "sung_vocal", min(0.9, 0.5 + ft["stable_frac"] / 2)
    elif ft["voiced_ratio"] > 0.15 and ft["stable_frac"] < 0.2:
        kind, conf = "speech", min(0.9, 0.5 + (0.2 - ft["stable_frac"]))
    else:
        kind, conf = "unclear", 0.3
    return dict(kind=kind, confidence=round(conf, 2), features={k: round(v, 3) for k, v in ft.items()})

# modes: arrangement / mix / master / sound_eng
REC = {
 "sung_vocal": (["arrangement", "mix", "master"], "غناء: التوزيع والميكس والماستر مناسبين. وهندسة الصوت لو التسجيل فيه دوشة."),
 "speech": (["sound_eng"], "كلام: هندسة الصوت (تنضيف). قولي: قرآن ولا بودكاست ولا صوت عادي؟ القرآن تنضيف بس من غير تغيير في الطبقة أو التوقيت."),
 "music_full": (["mix", "master"], "ده شغل كامل: ميكس وماستر مناسبين. التوزيع لا، الموسيقى موجودة."),
 "unclear": ([], "مش متأكد من نوع الصوت. قولي هو إيه وأنا أقترح عليك."),
}
def recommend(path):
    c = classify(path); modes, msg = REC[c["kind"]]
    return dict(kind=c["kind"], confidence=c["confidence"], recommended=modes, message_ar=msg,
                needs_user_answer=c["kind"] in ("speech", "unclear"), features=c["features"],
                note="recommendation only; user makes the final pick")
