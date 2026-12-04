"""BeatBot — نسخة شغالة من سطر الأوامر.
أمثلة:
  python -m mixeldabbah scales                      # عرض كل المقامات والسلالم
  python -m mixeldabbah song --maqam hijaz --root D --style mahragan --out output
  python -m mixeldabbah song --maqam ionian --root C --style pop --out output
  python -m mixeldabbah detect file.mid             # كشف المقام من ملف MIDI
  python -m mixeldabbah preset save mystyle --maqam kurd --root G --style saidi
  python -m mixeldabbah preset list
"""
import argparse, sys, os

# keep stdout UTF-8 so the plugin decodes Arabic replies correctly on Windows
if hasattr (sys.stdout, "reconfigure"):
    try: sys.stdout.reconfigure (encoding="utf-8", errors="replace"); sys.stderr.reconfigure (encoding="utf-8", errors="replace")
    except Exception: pass

def main():
    p = argparse.ArgumentParser(prog="mixeldabbah", description="BeatBot - مولّد توزيع MIDI شرقي وغربي")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("scales", help="عرض المقامات والسلالم")

    sp = sub.add_parser("song", help="توليد أغنية كاملة MIDI")
    sp.add_argument("--maqam", default="kurd")
    sp.add_argument("--root", default="G")
    sp.add_argument("--style", default="mahragan")
    sp.add_argument("--out", default="output")

    dp = sub.add_parser("detect", help="كشف المقام من ملف MIDI")
    dp.add_argument("file")

    tp = sub.add_parser("transcribe", help="تحويل صوت (wav/mp3) لمIDI + كشف المقام")
    tp.add_argument("file")
    tp.add_argument("--out", default="output")

    sc = sub.add_parser("school", help="دليل المكس والتوزيع من قنوات المرجع")
    sc.add_argument("style", nargs="?", default="wagdy_pop", help="مثال: wagdy_pop, tamer_ballad, sasa_mahragan, karem_maqsum, negm_layered")

    cf = sub.add_parser("classify", help="كشف لهجة الأغنية واقتراح الستايل")
    cf.add_argument("--lyrics", default=None, help="كلمات الأغنية (نص)")
    cf.add_argument("--bpm", type=float, default=None)
    cf.add_argument("--maqam", default=None)
    cf.add_argument("--rhythm", default=None)

    sp = sub.add_parser("service", help="JSON service for the plugin")
    sp.add_argument("--request-file", help="handle ONE request from this file and exit")
    sp.add_argument("--reply-file", help="write JSON reply to this file (used with pythonw.exe)")
    lp = sub.add_parser("listen", help="حلّل ميكس كامل: مقام، آلات، تونة، نقص، وضع أوتو")
    lp.add_argument("audio"); lp.add_argument("--out", default="listen_out")
    lp.add_argument("--auto", action="store_true", help="تشريح ومعايرة مستويات تلقائي")
    lp.add_argument("--stems-dir", help="مجلد فيه stems جاهزة (بدل Demucs)")
    cp = sub.add_parser("complete", help="كمّل التوزيع حوالين لحن جاهز (MIDI)")
    cp.add_argument("midi", help="ملف MIDI فيه اللحن")
    cp.add_argument("--style", default=None, help="ستايل أو سيبها auto")
    cp.add_argument("--maqam", default=None)
    cp.add_argument("--root", default=None)
    cp.add_argument("--bpm", type=float, default=None)
    cp.add_argument("--out", default="output")

    pp = sub.add_parser("preset", help="القوالب")
    pp.add_argument("action", choices=["save", "load", "list", "delete"])
    pp.add_argument("name", nargs="?")
    pp.add_argument("--maqam", default="kurd")
    pp.add_argument("--root", default="G")
    pp.add_argument("--style", default="mahragan")

    a = p.parse_args()

    if a.cmd == "scales":
        from .maqam import list_maqamat, FAMILIES
        items = list_maqamat()
        print(f"المجموع: {len(items)} مقام وسلم")
        for fam, names in FAMILIES.items():
            avail = [n for n in names if n in items]
            if avail:
                print(f"  {fam}: {', '.join(avail)}")
        return 0

    if a.cmd == "song":
        from .midi_engine import full_song_any, parts_to_midi
        from .styles import STYLE_MAP
        if a.style not in STYLE_MAP:
            print(f"ستايل غير معروف: {a.style}. المتاح: {', '.join(STYLE_MAP)}")
            return 1
        parts, bpm, struct = full_song_any(a.maqam, a.root, a.style)
        os.makedirs(a.out, exist_ok=True)
        files = parts_to_midi(parts, bpm=bpm, maqam=a.maqam, root=a.root)
        for name, mid in files.items():
            fp = os.path.join(a.out, f"{a.maqam}_{a.root}_{a.style}_{name}.mid")
            mid.save(fp)
            print(f"  {fp}")
        total = sum(len(v) for v in parts.values())
        print(f"تم: {len(parts)} تراك، {total} نغمة، {bpm} BPM")
        return 0

    if a.cmd == "detect":
        from .analysis import detect_maqam
        import mido
        pitches = [m.note for tr in mido.MidiFile(a.file).tracks for m in tr
                   if m.type == "note_on" and m.velocity > 0]
        for name, root, score in detect_maqam(pitches):
            print(f"المقام المكتشف: {name} على {root} (تطابق {score:.0%})")
        return 0

    if a.cmd == "transcribe":
        from .audio2midi import transcribe_to_file
        from .analysis import detect_maqam
        import mido
        os.makedirs(a.out, exist_ok=True)
        base = os.path.splitext(os.path.basename(a.file))[0]
        out, n = transcribe_to_file(a.file, os.path.join(a.out, base + "_transcribed.mid"))
        print(f"اتحول لـMIDI: {out} ({n} نغمة)")
        pitches = [m.note for tr in mido.MidiFile(out).tracks for m in tr
                   if m.type == "note_on" and m.velocity > 0]
        for name, root, score in detect_maqam(pitches):
            print(f"  {name} على {root} — {score}")
        return 0

    if a.cmd == "school":
        from .channel_school import school_guide
        from .signature_profiles import SIGNATURE_PROFILES, profile_guide
        from .egypt_profiles import EGYPT_PROFILES, egypt_guide
        if a.style in EGYPT_PROFILES:
            print(egypt_guide(a.style))
        elif a.style in SIGNATURE_PROFILES:
            print(profile_guide(a.style))
        else:
            print(school_guide(a.style))
        return 0

    if a.cmd == "classify":
        from .dialect_detect import classify_lyrics, suggest_style, DIALECT_NAMES_AR
        from .styles import STYLE_MAP
        dialect, score, hits = (None, 0, [])
        if a.lyrics:
            dialect, score, hits = classify_lyrics(a.lyrics)
        style = suggest_style(a.maqam, a.bpm, dialect, a.rhythm)
        if dialect:
            print(f"اللهجة المتوقعة: {DIALECT_NAMES_AR.get(dialect, dialect)} (كلمات: {', '.join(hits)})")
        else:
            print("اللهجة: غير محددة من الكلمات")
        print(f"الستايل المقترح: {style} — {STYLE_MAP[style].name_ar}")
        return 0

    if a.cmd == "service":
        from .service import main as _svc, handle
        if a.request_file:
            import json
            try:
                out = handle(json.load(open(a.request_file, encoding="utf-8-sig")))
            except Exception as e:
                out = {"ok": False, "error": str(e)[:300]}
            payload = json.dumps(out, ensure_ascii=False, default=str)
            if a.reply_file:
                with open(a.reply_file, "w", encoding="utf-8") as rf:
                    rf.write(payload)
            else:
                print(payload)
            return 0
        _svc(); return 0

    if a.cmd == "listen":
        from . import master_analyzer as M
        stems = None
        if a.stems_dir:
            stems = {os.path.splitext(f)[0]: os.path.join(a.stems_dir, f)
                     for f in sorted(os.listdir(a.stems_dir)) if f.endswith(".wav")}
        try:
            rep = (M.auto_master if a.auto else M.analyze_master)(a.audio, a.out, stems=stems)
        except RuntimeError as e:
            print("مشكلة:", e); return 1
        print(M.format_report(rep))
        return 0

    if a.cmd == "complete":
        import mido
        from .dialect_detect import complete_arrangement, suggest_style
        from .analysis import detect_maqam
        from .midi_engine import parts_to_midi
        from .styles import STYLE_MAP
        mid = mido.MidiFile(a.midi)
        pitches = [m.note for tr in mid.tracks for m in tr
                   if m.type == "note_on" and m.velocity > 0]
        if not pitches:
            print("مفيش نغمات في الملف"); return 1
        maqam, root = a.maqam, a.root
        if not (maqam and root):
            det = detect_maqam(pitches, top=1)
            if det: maqam, root = det[0][0], det[0][1]
            print(f"المقام المكتشف: {maqam} على {root}")
        style = a.style or suggest_style(maqam, a.bpm)
        print(f"الستايل: {style} — {STYLE_MAP[style].name_ar}")
        evs = [(p, 90, 240, i * 240) for i, p in enumerate(pitches)]
        parts, bpm, struct = complete_arrangement(evs, maqam, root, style, seed=1)
        files = parts_to_midi(parts, bpm=bpm, maqam=maqam, root=root)
        os.makedirs(a.out, exist_ok=True)
        for name, mfile in files.items():
            fp = os.path.join(a.out, f"complete_{style}_{name}.mid")
            mfile.save(fp)
            print(f"  {fp}")
        print(f"تم: {len(parts)} تراك، {bpm} BPM")
        return 0

    if a.cmd == "preset":
        from . import presets
        if a.action == "list":
            for pr in presets.list_presets():
                print(f"  {pr['name']} — {pr['saved_at']}")
        elif a.action == "save":
            fp = presets.save_preset(a.name, {"maqam": a.maqam, "root": a.root, "style": a.style})
            print(f"اتحفظ: {fp}")
        elif a.action == "load":
            print(presets.load_preset(a.name))
        elif a.action == "delete":
            print("اتمسح" if presets.delete_preset(a.name) else "مش موجود")
        return 0

if __name__ == "__main__":
    sys.exit(main())
