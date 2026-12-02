# Project persistence (his rule, Dec 2): BeatBot saves its work state with the
# project; on reopen it asks "أكمل من حيث وقفنا؟" and resumes where it stopped.
import json, os

FILE = "beatbot_state.json"

def save_state(project_dir, state):
    """state: plain dict (stage, maqam, root, style, done_steps, notes_ar...)."""
    state = dict(state)
    state["_version"] = 1
    with open(os.path.join(project_dir, FILE), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)

def load_state(project_dir):
    p = os.path.join(project_dir, FILE)
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None

def resume_prompt(project_dir):
    """What BeatBot asks when a project reopens, or None for a fresh project."""
    st = load_state(project_dir)
    if not st or st.get("stage") in (None, "done"):
        return None
    stage_ar = st.get("stage_ar", st.get("stage", ""))
    return {"state": st, "ask_ar": f"أهلا بيك تاني. وقفنا عند: {stage_ar}. أكمل من حيث وقفنا؟"}
