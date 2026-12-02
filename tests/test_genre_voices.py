import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import style_voices as SV, maqam_gate as G
from mixeldabbah.midi_engine import full_song_any, parts_to_midi
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
d = tempfile.mkdtemp()
for sid, extra in [("mahragan", ["bass_808", "stab", "hihat"]), ("sasa_mahragan", ["bass_808", "stab", "hihat"]), ("trap", ["bass_808", "hihat", "pad"]),
                   ("drill", ["bass_808", "hihat", "pad"]), ("classic_tarab", ["qanun"]), ("nasheed", ["pad", "daff"]), ("shaabi_pop", ["accordion"]), ("baladi", ["accordion"])]:
    for mq, rt in (("hijaz", "D"), ("bayati", "G")):
        parts, bpm, st = full_song_any(mq, rt, sid, seed=5)
        ok(all(len(parts.get(e, [])) > 0 for e in extra), f"{sid}/{mq}: genre parts present {extra}")
        files = parts_to_midi({k: v for k, v in parts.items() if v}, bpm=bpm); paths = []
        for k, m in files.items():
            if k == "FULL_mix": continue
            p = os.path.join(d, f"{sid}_{mq}_{k}.mid"); m.save(p); paths.append(p)
        c = G.check_midi(paths, mq, rt); ok(c["ok"], f"{sid}/{mq}: all pitched notes inside the maqam ({c})")
ok(len(full_song_any("rast", "C", "khaleeji")[0]["perc"]) > 0, "khaleeji percussion no longer empty")
ok(len(full_song_any("rast", "C", "iraqi")[0]["perc"]) > 0, "iraqi percussion no longer empty")
f = full_song_any("rast", "C", "funk")[0]["rhythm"]; j = full_song_any("rast", "C", "jazz")[0]["rhythm"]; ok(len(f) > 0 and len(f) != len(j), "funk_16 groove is its own pattern now")
t = full_song_any("hijaz", "D", "trap")[2]; ok(t == "trap", "trap uses its own structure"); ok(full_song_any("hijaz", "D", "nasheed")[2] == "nasheed", "nasheed uses its own structure")
print("ALL", n)
