import sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah.styles import STYLE_MAP, STYLE_LIST, FAMILIES
from mixeldabbah.midi_engine import full_song_any
from mixeldabbah import presets, feel as feelmod

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1
    else: failed += 1; print("FAIL:", name)

check("29+ styles defined", len(STYLE_LIST) >= 29)
check("4 families", set(FAMILIES) == {"oriental", "western", "electronic", "fusion"})  # negm_layered added the fusion family
for sid, st in STYLE_MAP.items():
    try:
        parts, bpm, struct = full_song_any('hijaz' if st.family=='oriental' else 'dorian', 'D', sid)
        total_notes = sum(len(v) for v in parts.values())
        check(f"style {sid} ({total_notes} notes)", total_notes > 100 and len(parts) >= 3)
    except Exception as e:
        check(f"style {sid} ({e!r:.50})", False)
tmp = tempfile.mkdtemp()
cfg = {"maqam": "hijaz", "root": "D", "bpm": 96, "style": "mahragan",
       "references": ["https://youtube.com/watch?v=example"], "notes": "test"}
presets.save_preset("my_setup", cfg, path=tmp)
rec = presets.load_preset("my_setup", path=tmp)
check("preset round-trip", rec["config"] == cfg)
check("preset listed", any(p["name"] == "my_setup" for p in presets.list_presets(path=tmp)))
check("preset delete", presets.delete_preset("my_setup", path=tmp))
# feel capture: humanized performance -> extract -> apply, offsets change
from mixeldabbah.midi_engine import humanize
base = [(60, 90, 480, i * 240) for i in range(16)]
perf = humanize(base, seed=7)
f = feelmod.extract_feel(perf)
check("feel extracted", f["note_count"] == 16 and f["timing_std"] > 0)
out = feelmod.apply_feel([(60, 90, 480, i * 240) for i in range(16)], f, strength=1.0, seed=1)
check("feel applied (offsets != 0)", any(o[3] != i * 240 for i, o in enumerate(out)))
check("feel profile json-safe", isinstance(__import__("json").dumps(f), str))
print(f"styles+presets+feel: {passed}/{passed+failed} PASS")
assert failed == 0
