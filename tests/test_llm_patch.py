import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import llm_chat, patch_select, service
import json
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m); 
    if not c: sys.exit(1)
fb = lambda t: service._chat(t, None)
good = lambda u, h, b: {"candidates": [{"content": {"parts": [{"text": json.dumps({"intent": "tuning", "reply_ar": "تمام"})}]}}]}
r = llm_chat.route("x", fb, env={"GEMINI_API_KEY": "k"}, http=good); ok(r["via"] == "gemini" and r["intent"] == "tuning", "gemini ok")
def boom(u, h, b): raise OSError("net")
r = llm_chat.route("مقام", fb, env={"GEMINI_API_KEY": "k"}, http=boom); ok(r["via"] == "keywords" and r["intent"] == "report_maqam", "net failure -> keywords")
def gq(u, h, b):
    if "google" in u: return {"candidates": [{"content": {"parts": [{"text": "not json"}]}}]}
    return {"choices": [{"message": {"content": json.dumps({"intent": "propose", "reply_ar": "ok"})}}]}
r = llm_chat.route("x", fb, env={"GEMINI_API_KEY": "k", "GROQ_API_KEY": "g"}, http=gq); ok(r["via"] == "groq", "gemini bad json -> groq")
bad = lambda u, h, b: {"choices": [{"message": {"content": json.dumps({"intent": "rm -rf", "reply_ar": "x"})}}]}
r = llm_chat.route("x", fb, env={"GROQ_API_KEY": "g"}, http=bad); ok(r["via"] == "keywords", "invalid intent rejected")
r = llm_chat.route("مقام", fb, env={}); ok(r["via"] == "keywords", "no keys -> keywords")
d = tempfile.mkdtemp()
for f in ["Init.vstpreset", "Pluck/Oud Warm.vstpreset", "Pads/Strings Wide.fxp", "FX/Riser.vstpreset", "x.txt"]:
    os.makedirs(os.path.dirname(os.path.join(d, f)) or d, exist_ok=True); open(os.path.join(d, f), "w").write("x")
ps = patch_select.scan_presets([d]); ok(len(ps) == 4, "scan finds 4 preset files")
ok(patch_select.choose("oud", ps).endswith("Oud Warm.vstpreset"), "oud -> Oud Warm")
ok(patch_select.choose("strings", ps).endswith("Strings Wide.fxp"), "strings -> Strings Wide")
ok(patch_select.choose("nay", ps) is None, "no match -> None (no random pick)")
print("ALL", n)
