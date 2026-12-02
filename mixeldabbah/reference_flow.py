"""Reference confirm loop. The tool never arranges 'like song X' on a guess:
 propose(title/url) -> UI shows the name and plays it in the YouTube panel -> yes/no.
 yes -> confirmed (only then reference_match runs).  no -> asks for HIS reference
 (YouTube link, song name, or audio file path) and uses that one.
Candidates come from (a) his own words ("زي أغنية X") or (b) an optional suggestion
supplied by the caller; the tool does not invent song names. Lookup is yt-dlp ytsearch
(local feature, UNTESTED against live YouTube from here; the resolver is injectable).
State is a plain dict stored by the plugin."""
import re

YES = re.compile(r"(^|\s)(اه|أه|ايوه|أيوه|تمام|موافق|ماشي|yes|y|ok|okay|correct)(\s|$)", re.I)
NO = re.compile(r"(^|\s)(لا|لأ|مش هي|مش دي|no|n|wrong|nope)(\s|$)", re.I)
URL = re.compile(r"https?://\S+")
_AUDIO = (".wav", ".mp3", ".flac", ".m4a")

def new_state(): return {"stage": "none", "candidate": None, "confirmed": None, "rounds": 0}

def default_resolver(query_or_url):
    """-> {title, url, embed_url, id} or None. Uses yt-dlp search/metadata only (no download)."""
    try:
        import yt_dlp
        target = query_or_url if query_or_url.startswith("http") else f"ytsearch1:{query_or_url}"
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "noplaylist": True}) as y:
            info = y.extract_info(target, download=False)
        if "entries" in info:
            info = (info["entries"] or [None])[0]
        if not info:
            return None
        vid = info.get("id")
        return {"title": info.get("title"), "url": info.get("webpage_url") or f"https://www.youtube.com/watch?v={vid}",
                "embed_url": f"https://www.youtube.com/embed/{vid}", "id": vid}
    except Exception:
        return None

def _show(c):
    return f"المرجع المقترح: «{c['title']}». شغّلته في لوحة اليوتيوب. هل ده المقصود؟ (أيوه / لا)"

def propose(query, state=None, resolver=None, emit=None):
    """Start the loop from a song name/link (his words, or a caller suggestion)."""
    st = dict(state or new_state()); resolver = resolver or default_resolver
    say = emit or (lambda m: None)
    say("بدوّر على الأغنية في يوتيوب…")
    c = resolver(query)
    say(f"لقيت: {c['title']}" if c else "ملقيتش حاجة بالاسم ده.")
    if not c:
        st["stage"] = "ask_own"
        return {"reply_ar": "ملقيتش الأغنية دي. ابعتلي لينك يوتيوب أو اسم تاني أو ملف صوت.", "state": st, "action": None}
    st.update(stage="confirm", candidate=c, rounds=st.get("rounds", 0) + 1)
    return {"reply_ar": _show(c), "state": st, "action": "play", "play": c}

def step(text, state, resolver=None):
    """-> {reply_ar, state, action: None|'play'|'confirmed', play?, reference?}"""
    st = dict(state or new_state()); resolver = resolver or default_resolver
    t = text.strip()
    if st["stage"] == "confirm":
        if NO.search(" " + t.lower() + " "):
            st.update(stage="ask_own", candidate=None)
            return {"reply_ar": "تمام. ابعتلي المرجع بتاعك: لينك يوتيوب أو اسم الأغنية أو ملف صوت.", "state": st, "action": None}
        if YES.search(" " + t.lower() + " "):
            st.update(stage="confirmed", confirmed=st["candidate"])
            return {"reply_ar": "اتفقنا. هاخد من المرجع الإيقاع والكثافة والشكل بس، والنغمات كلها من مقام تراكك.",
                    "state": st, "action": "confirmed", "reference": st["confirmed"]}
        return {"reply_ar": "رد بأيوه أو لا: " + _show(st["candidate"]), "state": st, "action": None}
    if st["stage"] == "ask_own":
        if t.lower().endswith(_AUDIO) and not URL.search(t):
            c = {"title": t.replace("\\", "/").split("/")[-1], "url": None, "embed_url": None, "file": t, "id": None}
        else:
            m = URL.search(t); c = resolver(m.group(0) if m else t)
        if not c:
            return {"reply_ar": "برضه ملقيتش. جرّب لينك يوتيوب مباشر أو ملف صوت.", "state": st, "action": None}
        st.update(stage="confirmed", confirmed=c, candidate=c)
        return {"reply_ar": f"تمام، هستخدم مرجعك: «{c['title']}».", "state": st, "action": "confirmed", "reference": c,
                "play": c if c.get("embed_url") else None}
    return {"reply_ar": "ابدأ باسم أغنية أو لينك عشان أعمل مرجع.", "state": st, "action": None}
