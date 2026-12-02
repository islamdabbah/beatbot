"""Preset save/load: user's settings, style, references, arrangements as JSON files."""
import json, os, time

DEFAULT_DIR = os.path.join(os.path.expanduser("~"), ".mixeldabbah", "presets")

def _dir(path=None):
    d = path or DEFAULT_DIR
    os.makedirs(d, exist_ok=True)
    return d

def save_preset(name, config, path=None):
    """config: dict with maqam, root, bpm, style, parts, references (list of YouTube links), notes."""
    d = _dir(path)
    rec = {"name": name, "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"), "config": config}
    fp = os.path.join(d, f"{name}.json")
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)
    return fp

def load_preset(name, path=None):
    fp = os.path.join(_dir(path), f"{name}.json")
    with open(fp, encoding="utf-8") as f:
        return json.load(f)

def list_presets(path=None):
    d = _dir(path)
    out = []
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".json"):
            with open(os.path.join(d, fn), encoding="utf-8") as f:
                rec = json.load(f)
            out.append({"name": rec["name"], "saved_at": rec["saved_at"]})
    return out

def delete_preset(name, path=None):
    fp = os.path.join(_dir(path), f"{name}.json")
    if os.path.exists(fp):
        os.remove(fp); return True
    return False
