"""Optional LLM chat (Gemini / Groq). The LLM ONLY maps free text to one of the
fixed intents; it never writes notes or touches audio. Falls back to the keyword
router on any failure. The HTTP transport is injectable so tests need no network.
API keys come from env GEMINI_API_KEY / GROQ_API_KEY (never stored in the repo)."""
import json, os, urllib.request

INTENTS = ["report_maqam", "empty_sections", "tuning", "propose", "unknown"]
PERSONA = ("اتكلم بالعامية المصرية بس، بشكل طبيعي ومباشر وخفيف، زي صاحب شغل في الاستوديو بيكلم زميله. "
           "مفيش فصحى ولا رسميات. جمل قصيرة. لو مش متأكد اسأل سؤال واحد بس. ما تخترعش مقام ولا نغمة من عندك.")
SYSTEM = (PERSONA + " You route a message from an Arabic music producer to ONE intent. "
          "Reply with JSON only: {\"intent\": one of %s, \"reply_ar\": short Egyptian-Arabic reply}. "
          "intents: report_maqam=ask which maqam; empty_sections=find gaps/empty parts; "
          "tuning=check tuning of instruments; propose=arrange/mix/master proposal; unknown=none." % INTENTS)

def _sys(text):
    from .chatlang import reply_language_instruction
    return SYSTEM + " " + reply_language_instruction(text) + " (reply_ar holds the reply in the user's language)"

def _http(url, headers, body, timeout=20):
    req = urllib.request.Request(url, json.dumps(body).encode(), headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

def _gemini(text, key, http):
    url = ("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=" + key)
    r = http(url, {"Content-Type": "application/json"},
             {"systemInstruction": {"parts": [{"text": _sys(text)}]},
              "contents": [{"role": "user", "parts": [{"text": text}]}],
              "generationConfig": {"responseMimeType": "application/json"}})
    return r["candidates"][0]["content"]["parts"][0]["text"]

def _groq(text, key, http):
    r = http("https://api.groq.com/openai/v1/chat/completions",
             {"Content-Type": "application/json", "Authorization": "Bearer " + key},
             {"model": "llama-3.3-70b-versatile", "response_format": {"type": "json_object"},
              "messages": [{"role": "system", "content": _sys(text)}, {"role": "user", "content": text}]})
    return r["choices"][0]["message"]["content"]

def route(text, fallback, env=None, http=None):
    env = os.environ if env is None else env
    http = http or _http
    for name, fn in (("gemini", _gemini), ("groq", _groq)):
        key = env.get(name.upper() + "_API_KEY")
        if not key:
            continue
        try:
            d = json.loads(fn(text, key, http))
            if d.get("intent") in INTENTS and isinstance(d.get("reply_ar"), str):
                return {"intent": d["intent"], "reply_ar": d["reply_ar"], "via": name}
        except Exception:
            continue          # bad key, network, malformed JSON -> next provider
    return {**fallback(text), "via": "keywords"}
