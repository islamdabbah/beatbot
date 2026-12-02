"""Consult loop: propose an arrangement, ask 'what do you think?', revise from
his answer, and only finalize after an explicit yes. Nothing is written to MIDI
until status == 'approved'.
Feedback is parsed from simple Arabic/English keywords (the chat LLM, when a key
is set, can map free text to the same operations: add/remove/tempo/density)."""
import copy, re

def propose(maqam, root, style_id, roles, bpm, matches=None):
    return {"status": "proposed", "round": 1, "maqam": maqam, "root": root,
            "style": style_id, "bpm": bpm, "roles": [r for r, _ in roles] if roles and isinstance(roles[0], tuple) else list(roles),
            "matches": matches or {}, "history": []}

def describe(p, lang="ar"):
    inst = "، ".join(p["roles"]) if lang == "ar" else ", ".join(p["roles"])
    if lang == "ar":
        return (f"مقترح التوزيع (جولة {p['round']}): مقام {p['maqam']} على {p['root']}، ستايل {p['style']}، "
                f"{p['bpm']} BPM، الآلات: {inst}. رأيك إيه؟ أعدّل حاجة ولا نعتمد؟")
    return (f"Proposed arrangement (round {p['round']}): {p['maqam']} on {p['root']}, style {p['style']}, "
            f"{p['bpm']} BPM, instruments: {inst}. What do you think? Change anything or approve?")

_YES = re.compile(r"(^|\s)(تمام|اعتمد|موافق|ماشي|حلو|approve|yes|ok|good)(\s|$)", re.I)
_FASTER = re.compile(r"(أسرع|اسرع|faster)", re.I)
_SLOWER = re.compile(r"(أبطأ|ابطأ|أهدى|اهدى|slower)", re.I)

def revise(p, feedback, known_roles=("oud", "qanun", "ney", "strings", "piano", "bass", "drums", "percussion", "accordion", "guitar", "synth", "brass")):
    q = copy.deepcopy(p)
    q["history"].append(feedback)
    fb = feedback.strip()
    low = fb.lower()
    changed = False
    for r in known_roles:
        if re.search(rf"(شيل|احذف|بدون|remove|without|no)\s+{r}", low):
            if r in q["roles"]:
                q["roles"].remove(r); changed = True
        elif re.search(rf"(ضيف|زود|add|with|more)\s+{r}", low):
            if r not in q["roles"]:
                q["roles"].append(r); changed = True
    if _FASTER.search(fb):
        q["bpm"] = int(q["bpm"] * 1.1); changed = True
    if _SLOWER.search(fb):
        q["bpm"] = int(q["bpm"] * 0.9); changed = True
    if changed:
        q["round"] += 1; q["status"] = "proposed"
    elif _YES.search(" " + fb + " "):
        q["status"] = "approved"
    else:
        q["status"] = "needs_clarification"
    return q
