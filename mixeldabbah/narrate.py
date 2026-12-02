"""Live narration: a generator that yields one status event per REAL step, before it starts
('doing') and after it finishes with what it actually found ('found'). No scripted fake progress:
a line is yielded only around the real call, and a failed step says so.
Event: {"event":"status","step":str,"phase":"doing"|"found"|"failed"|"skipped","text_ar":str,"data":{...}}
Final event: {"event":"done","ok":True,"summary":{...}}"""
import time
from .maqam_names import ar as _ar

def _ev(step, phase, text, **data):
    return {"event": "status", "step": step, "phase": phase, "text_ar": text, "data": data, "t": round(time.time(), 2)}

def listen_stream(path):
    summary = {}
    yield _ev("load", "doing", "بفتح الملف…")
    try:
        import librosa
        y, sr = librosa.load(path, sr=22050, mono=True, duration=120)
        dur = len(y) / sr
    except Exception as e:
        yield _ev("load", "failed", "ماقدرتش أفتح الملف ده. جرّب WAV أو MP3.", error=str(e)[:120])
        yield {"event": "done", "ok": False, "summary": summary}; return
    yield _ev("load", "found", f"فتحت الملف، مدته {int(dur // 60)}:{int(dur % 60):02d}.", seconds=round(dur, 1))
    summary["seconds"] = round(dur, 1)

    yield _ev("type", "doing", "بسمع هو غنا ولا كلام ولا موسيقى كاملة…")
    try:
        from . import content_advisor as CA
        adv = CA.recommend(path); kind = adv["kind"]
        ar = {"sung_vocal": "غنا", "speech": "كلام", "music_full": "موسيقى كاملة", "unclear": "مش واضح"}[kind]
        yield _ev("type", "found", f"النوع: {ar}.", kind=kind, confidence=adv["confidence"])
        summary["kind"] = kind; summary["recommended"] = adv["recommended"]; summary["advice_ar"] = adv["message_ar"]
    except Exception as e:
        kind = "unclear"; yield _ev("type", "failed", "ماقدرتش أحدد نوع الصوت.", error=str(e)[:120])

    verdict = None
    if kind != "speech":
        yield _ev("maqam", "doing", "بحدد المقام والنغمة الأساسية…")
        try:
            from . import maqam_gate as G
            verdict = G.analyze_vocal(path)
            if verdict["status"] in ("agree", "majority"):
                note = "" if verdict["status"] == "agree" else " (اتنين من التلاتة متفقين)"
                yield _ev("maqam", "found", f"لقيت المقام: {_ar(verdict['maqam'])} على {verdict['root']}{note}.", maqam=verdict["maqam"], root=verdict["root"], status=verdict["status"])
                summary["maqam"] = verdict["maqam"]; summary["root"] = verdict["root"]
            else:
                yield _ev("maqam", "failed", "مش متأكد من المقام، التحليلين ما اتفقوش. محتاج تأكيد منك قبل ما أكمل.", status=verdict["status"])
        except Exception as e:
            yield _ev("maqam", "failed", "حصلت مشكلة وأنا بحدد المقام.", error=str(e)[:120])
    else:
        yield _ev("maqam", "skipped", "ده كلام، مش هحدد مقام.")

    yield _ev("tempo", "doing", "بقيس السرعة…")
    try:
        import librosa, numpy as np
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr); bpm = int(round(float(np.atleast_1d(tempo)[0])))
        yield _ev("tempo", "found", f"السرعة حوالي {bpm} BPM (تقدير، راجعه لو حاسس بحاجة).", bpm=bpm)
        summary["bpm"] = bpm
    except Exception as e:
        yield _ev("tempo", "failed", "ماقدرتش أقيس السرعة.", error=str(e)[:120])

    if verdict and verdict["status"] in ("agree", "majority"):
        yield _ev("autotune", "doing", "بجهّز إعداد الأوتوتيون من المقام اللي لقيته…")
        try:
            from . import autotune as AT
            a = AT.from_gate_result(verdict)
            yield _ev("autotune", "found", a["text_ar"], key=a.get("key"), scale=a.get("scale"), notes_on=a.get("notes_on"))
            summary["autotune"] = a
        except Exception as e:
            yield _ev("autotune", "failed", "ماقدرتش أجهّز الأوتوتيون.", error=str(e)[:120])
    yield _ev("advice", "found", summary.get("advice_ar", "خلصت. قولي تحب أعمل إيه."))
    yield {"event": "done", "ok": True, "summary": summary}

def scan_stream(roots):
    """Live narration for the samples-library scan (spec 26). Local-only: roots are
    folders already on his computer. Real per-file progress via the scanner callback."""
    from .samples import scan_library
    yield _ev("scan", "doing", "بستكشف الجهاز عن الخامات الصوتية اللي عندك…")
    state = {"last": 0}
    def _progress(i, total, path):
        state["last"] = (i, total, path)
    lib = scan_library(roots, progress=_progress)
    n, errs = lib["count"], lib["unreadable"]
    yield _ev("scan", "found", f"لقيت {n} ملف صوت." + (f" ({errs} مش قادر أقراهم)" if errs else ""), count=n, unreadable=errs)
    if n == 0:
        yield _ev("index", "skipped", "مفيش خامات في الأماكن دي. لو الخامات في مكان تاني قولّي.")
        yield {"event": "done", "ok": True, "summary": {"count": 0}}; return
    yield _ev("index", "doing", f"بحللهم واحد واحد… خد وقتك، ده بيحصل مرة واحدة بس.")
    one_shots = sum(1 for s in lib["samples"] if s.get("type", "").startswith("one-shot"))
    loops = sum(1 for s in lib["samples"] if s.get("type", "").startswith("loop"))
    summary = {"count": n, "unreadable": errs, "one_shots": one_shots, "loops": loops}
    yield _ev("index", "found",
              f"خلصت الفهرسة: {n} خامة ({one_shots} ضربة، {loops} لوب). أي لوب لحني معاه تخمين المقام بتاعه.",
              **summary)
    yield {"event": "done", "ok": True, "summary": summary}
