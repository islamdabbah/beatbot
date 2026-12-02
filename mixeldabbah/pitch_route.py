"""Where pitch repair runs, per host (his 9:03 + 9:04 voice notes):
- FL Studio WITH NewTone installed -> the NewTone automation layer (best-effort,
  UI-untested on his PC) with automatic fallback to the built-in engine correction.
- FL Studio WITHOUT NewTone -> tell him in clear Arabic how to load NewTone inside
  FL Studio, AND continue now with the built-in engine (never leave him uncorrected).
- Any other host, or an unknown host -> NO NewTone attempt, NO message: the built-in
  engine correction is the guaranteed baseline everywhere. Users of other DAWs fix
  pitch with their own tools if they want manual control; we never name another DAW's
  pitch tool in the UI because those names are not verified (his 9:04 instruction)."""

FL_WORDS = ("fl studio", "flstudio", "fruity loops", "fruityloops")

MSG_NO_NEWTONE_AR = (
    "مش لاقي NewTone عندك في FL Studio. لو عايز تصحيح يدوي: حمّل NewTone جوه FL Studio "
    "وقولي. هكمل دلوقتي بالمصحح المدمج بتاعي على نفس المقام — مش هسيبك من غير تصحيح."
)


def normalize_host(host_name):
    """Raw host name (from the plugin wrapper at runtime; UNTESTED there) -> 'fl_studio' |
    'other' | 'unknown'. Other DAWs are recognized only to SKIP NewTone silently."""
    if not host_name:
        return "unknown"
    h = host_name.strip().lower()
    if not h:
        return "unknown"
    return "fl_studio" if any(w in h for w in FL_WORDS) else "other"


def detect_host(explicit=None, env=None):
    """explicit: host name supplied by the C++ editor at runtime (wins). env: mapping for
    the BEATBOT_HOST override (tests / CLI). Anything missing -> 'unknown'."""
    if explicit:
        return normalize_host(explicit)
    env = env if env is not None else {}
    v = env.get("BEATBOT_HOST", "")
    return normalize_host(v)


def newtone_present(plugin_names):
    """plugin_names: installed plugin names from the instrument/effect scan. TESTED."""
    return any("newtone" in (n or "").lower() for n in plugin_names)


def pitch_repair_route(host, newtone_found):
    """-> dict(route, message_ar). route 'newtone' means: TRY the automation layer and
    fall back to the engine on any step failure (that fallback lives in newtone_auto).
    route 'engine' means: built-in engine correction only. TESTED."""
    if host == "fl_studio":
        if newtone_found:
            return {"route": "newtone", "message_ar": None}
        return {"route": "engine", "message_ar": MSG_NO_NEWTONE_AR}
    return {"route": "engine", "message_ar": None}
