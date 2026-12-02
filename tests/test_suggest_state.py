import sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah.suggest import suggest_missing, suggestion_message_ar
from mixeldabbah.project_state import save_state, load_state, resume_prompt

results = []
def check(name, cond):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)

# suggest: missing roles get free suggestions, installed ones don't
plugins = [{"name": " Kontakt Bass Studio "}]
missing = suggest_missing(["bass", "strings", "oud"], plugins)
check("installed role not suggested", all(m["role"] != "bass" for m in missing))
check("missing roles suggested free", {m["role"] for m in missing} == {"strings", "oud"} and all("مجاني" in m["why_ar"] for m in missing))
msg = suggestion_message_ar(missing)
check("message never forces", "براحتك خالص" in msg)
check("nothing missing -> proceeds", "موجودة" in suggestion_message_ar([]))

# project state: save -> resume prompt -> done -> no prompt
d = tempfile.mkdtemp()
check("fresh project: no prompt", resume_prompt(d) is None)
save_state(d, {"stage": "mix", "stage_ar": "الميكس", "maqam": "hijaz"})
r = resume_prompt(d)
check("resume prompt mentions stage", r and "الميكس" in r["ask_ar"] and "أكمل" in r["ask_ar"])
check("state round-trips", load_state(d)["maqam"] == "hijaz")
save_state(d, {"stage": "done"})
check("done project: no prompt", resume_prompt(d) is None)

failed = [n for n, ok in results if not ok]
print(f"\nSCOREBOARD: {len(results) - len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)
