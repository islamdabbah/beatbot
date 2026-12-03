"""Local JSON-lines service the plugin talks to (one request per line on stdin,
one JSON reply per line on stdout). Keeps all heavy Python work out of the DAW
process. Commands:
  {"cmd":"ping"}
  {"cmd":"scan","dirs":[...]}                      -> installed plugins
  {"cmd":"listen","audio":path,"out":dir}          -> maqam, instruments, tuning, gaps
  {"cmd":"listen_stream","audio":path}             -> MANY lines: status events as steps happen, then {"event":"done"}
  {"cmd":"empty","audio":path}                     -> empty sections + fill options
  {"cmd":"propose","maqam":..,"root":..,"style":..,"bpm":..,"roles":[..]}
  {"cmd":"reply","proposal":{..},"text":"..."}     -> revised / approved proposal
  {"cmd":"deliver","proposal":{..approved..},"out":dir,"dirs":[..]}
  {"cmd":"chat","text":"..."}                      -> intent + answer (rule-based; LLM optional)
"""
import json, os, sys, traceback

# the plugin reads our stdout as UTF-8 (JUCE createStringFromData); Windows pipes
# default to cp1256/cp1252 and would mojibake the Arabic replies
if hasattr (sys.stdout, "reconfigure"):
    sys.stdout.reconfigure (encoding="utf-8", errors="replace")
    sys.stderr.reconfigure (encoding="utf-8", errors="replace")

def _chat(text, state):
    t = text.strip().lower()
    if any(k in t for k in ("مقام", "maqam")):
        return {"intent": "report_maqam", "reply_ar": "هحلل التراك وأقولك المقام."}
    if any(k in t for k in ("فاضي", "empty", "intro", "انترو")):
        return {"intent": "empty_sections", "reply_ar": "هدور على الأجزاء الفاضية."}
    if any(k in t for k in ("شرح", "تشريح", "tune", "نشاز")):
        return {"intent": "tuning", "reply_ar": "هفحص تونة كل آلة."}
    if any(k in t for k in ("وزع", "arrange", "توزيع")):
        return {"intent": "propose", "reply_ar": "هقترح توزيع وأسألك رأيك."}
    return {"intent": "unknown", "reply_ar": "مش فاهم قصدك بالظبط. تقصد مقام، أجزاء فاضية، تشريح، ولا توزيع؟"}

_EMIT = None   # set by main(): writes a {"event":"status"} line immediately

def handle(req):
    cmd = req.get("cmd")
    if cmd == "ping":
        return {"ok": True, "pong": True}
    if cmd == "listen_stream":          # yields many lines (generator); main() writes each as it is produced
        from . import narrate
        return narrate.listen_stream(req["audio"])
    if cmd == "scan":
        from . import instrument_match as IM
        return {"ok": True, "plugins": IM.scan_plugins(req.get("dirs"), probe=bool(req.get("probe")))}
    if cmd == "listen":
        from . import master_analyzer as M
        rep = M.analyze_master(req["audio"], req["out"], stems=req.get("stems"))
        return {"ok": True, "report": rep, "text_ar": M.format_report(rep)}
    if cmd == "empty":
        from . import empty_sections as ES
        secs = ES.find_empty_sections(req["audio"])
        return {"ok": True, "sections": secs,
                "proposals": [ES.propose_fill(s, req.get("maqam", "kurd"), req.get("root", "D"), req.get("style", "wagdy_pop")) for s in secs]}
    if cmd == "propose":
        from . import consult as C
        p = C.propose(req["maqam"], req["root"], req["style"], req.get("roles", []), req["bpm"])
        return {"ok": True, "proposal": p, "text_ar": C.describe(p)}
    if cmd == "reply":
        from . import consult as C
        p = C.revise(req["proposal"], req["text"])
        return {"ok": True, "proposal": p, "text_ar": C.describe(p) if p["status"] == "proposed" else
                ("تمام، اتعتمد." if p["status"] == "approved" else "ممكن توضح أكتر؟ أضيف أو أشيل آلة، أو أسرع/أبطأ؟")}
    if cmd == "deliver":
        from . import pipeline as PL, instrument_match as IM
        from .midi_engine import full_song_any
        pr = req["proposal"]
        if pr.get("status") != "approved":
            return {"ok": False, "error": "proposal not approved"}
        parts, bpm, _ = full_song_any(pr["maqam"], pr["root"], pr["style"], seed=req.get("seed", 7))
        plugs = IM.scan_plugins(req.get("dirs"), probe=True)
        man = PL.deliver(parts, pr["bpm"] or bpm, pr["maqam"], pr["root"], pr["style"], plugs, req["out"], preset_dirs=req.get("preset_dirs") or ())
        return {"ok": True, "manifest": man}
    if cmd == "run":
        from . import executor
        return executor.run(req.get("mode"), req.get("content", "music"), req.get("audio"), req["out"],
                            proposal=req.get("proposal"), plugin_dirs=req.get("dirs"), preset_dirs=req.get("preset_dirs") or ())
    if cmd == "flow_deliver":
        # Post-gate continuation of the confirmed screen flow: he confirmed the detected
        # maqam/root on the gate screen (that tap IS the maqam gate), so generate on those
        # values and run the adaptive repair-first stageflow (pipeline.deliver ->
        # stageflow.run_adaptive) through arrangement/mix/master. Returns per-track Arabic
        # summaries for the tracks screen. style: from the request once the needs screen
        # feeds one; default mahragan (his main genre) until then - documented default,
        # not a silent musical choice by the bot. Engine path is test-covered; the C++
        # caller is not (no Windows UI test).
        from . import pipeline as PL, instrument_match as IM, maqam as MQ
        from .midi_engine import full_song_any
        mq, rt = req.get("maqam"), req.get("root")
        if not mq or not rt or mq not in MQ.MAQAMAT or rt not in MQ.NOTE_NAMES:
            return {"ok": False, "error": "maqam/root missing or unknown",
                    "reply_ar": "المقام والدرجة لازم يكونوا متأكدين قبل ما أبني التوزيع — ارجع خطوة وسمع تاني."}
        style = req.get("style") or "mahragan"
        parts, bpm, _ = full_song_any(mq, rt, style, seed=req.get("seed", 7))
        plugs = IM.scan_plugins(req.get("dirs"), probe=True)
        man = PL.deliver(parts, req.get("bpm") or bpm, mq, rt, style, plugs, req["out"],
                         preset_dirs=req.get("preset_dirs") or (),
                         vocal_audio=req.get("vocal"), emit=_EMIT)
        ar = {"bass": "باص", "bass_808": "باص 808", "chords": "أورج", "lead": "ليد",
              "rhythm": "إيقاع", "perc": "بيركشن", "perc_kit": "درامز", "perc_riq": "رق",
              "perc_drum": "طبل", "hihat": "هايهات", "daff": "دف",
              "qanun": "قانون", "strings": "وتريات", "harmony": "هارموني",
              "pad": "باد", "accordion": "أكورديون", "stab": "ستاب", "vocal": "صوت"}
        tracks = [{"part": t["part"], "name": t["name"],
                   "name_ar": ar.get(t["part"], t["part"])} for t in man["layout"]]
        return {"ok": True, "manifest": man, "tracks": tracks}
    if cmd == "flow":
        from . import arrangement_flow as AF
        reply, st, action = AF.step(req.get("text", ""), req.get("state"), os.path.join(req["out"], "options"),
                                        allow_mix=req.get("allow_mix", True), auto_mix=bool(req.get("auto_mix")), emit=_EMIT)
        out = {"ok": True, "reply_ar": reply, "state": st, "action": action}
        if action == "mix_master":
            from . import pipeline as PL, instrument_match as IM
            from .midi_engine import full_song_any
            i, o = st["idea"], st["options"][st["picked"] - 1]
            if req.get("vocal"):      # maqam-match gate: never mix/deliver music that is off the vocal's maqam
                from . import maqam_gate as G
                gr = G.gate(req["vocal"], [os.path.join(o["dir"], f) for f in os.listdir(o["dir"]) if f.endswith(".mid")], i["maqam"], i["root"])
                out["gate"] = gr
                if not gr["deliver"]:
                    out["action"] = "blocked_by_gate"; out["reply_ar"] = gr["reason_ar"]; return out
            parts, bpm, _ = full_song_any(i["maqam"], i["root"], i["style"], seed=o["seed"])
            plugs = IM.scan_plugins(req.get("dirs"), probe=True)
            man = PL.deliver(parts, o["bpm"], i["maqam"], i["root"], i["style"], plugs,
                             os.path.join(req["out"], "mix_master"), preset_dirs=req.get("preset_dirs") or (), emit=_EMIT)
            out["manifest"] = man
        return out
    if cmd == "check":
        from . import error_detect as ED
        return {"ok": True, **ED.analyze(req["audio"], req.get("maqam"), req.get("root"), req.get("content", "music"))}
    if cmd == "gate":
        from . import maqam_gate as G
        import glob
        mids = req.get("midi") or sorted(glob.glob(os.path.join(req["midi_dir"], "*.mid")))
        return {"ok": True, **G.gate(req["vocal"], mids, req.get("maqam"), req.get("root"))}
    if cmd == "prefs":
        from . import prefs
        return prefs.handle(req)
    if cmd == "ref":
        from . import reference_flow as RF
        if req.get("query"):
            return {"ok": True, **RF.propose(req["query"], req.get("state"), emit=_EMIT)}
        return {"ok": True, **RF.step(req.get("text", ""), req.get("state"))}
    if cmd == "yt_search":
        from . import yt_search as YS
        if _EMIT: _EMIT(f"بدوّر في يوتيوب على: {req.get('query', '')}…")
        r = YS.search(req.get("query", ""), int(req.get("n", 8)))
        if _EMIT: _EMIT(f"لقيت {len(r)} نتيجة." if r else "ملقيتش نتايج.")
        return {"ok": True, "results": r}
    if cmd == "plan":
        from . import modes
        return modes.plan(req.get("mode"), req.get("content", "music"))
    if cmd == "chat":
        from . import modes
        m = modes.detect_mode(req.get("text", ""))
        if m:
            c = modes.detect_content(req.get("text", ""))
            return {"ok": True, "intent": "set_mode", "mode": m, "content": c, "plan": modes.plan(m, c),
                    "reply_ar": "تمام، وضع: " + modes.MODES[m]["ar"], "via": "keywords"}
        from . import llm_chat
        d = llm_chat.route(req.get("text", ""), lambda t: _chat(t, req.get("state")))
        return {"ok": True, **d}
    return {"ok": False, "error": f"unknown cmd {cmd}"}

def main():
    global _EMIT
    def _emit(m):
        sys.stdout.write(json.dumps({"event": "status", "text_ar": m}, ensure_ascii=False) + "\n"); sys.stdout.flush()
    _EMIT = _emit
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            out = handle(json.loads(line))
        except Exception as e:
            out = {"ok": False, "error": str(e)[:300], "trace": traceback.format_exc()[-400:]}
        import types
        for o in (out if isinstance(out, types.GeneratorType) else [out]):
            sys.stdout.write(json.dumps(o, ensure_ascii=False, default=str) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()
