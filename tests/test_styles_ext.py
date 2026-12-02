import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import styles as S, arrangement_flow as A
from mixeldabbah.midi_engine import full_song_any
n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)
ok("nasheed" in S.STYLE_MAP, "nasheed style exists")
parts, bpm, _ = full_song_any("bayati", "D", "nasheed", seed=7); ok(sum(len(v) for v in parts.values()) > 0, "nasheed generates MIDI")
ok(A.parse_idea("عايز اناشيد بياتي على الري")["style"] == "nasheed", "chat picks nasheed from Egyptian text")
ok(A.parse_idea("عايز تراب كرد على لا")["style"] == "trap" and A.parse_idea("مهرجان حجاز على ري")["style"] == "mahragan", "trap and mahragan from chat")
ok(S.CLEANUP_ONLY[0]["id"] == "quran" and "quran" not in S.STYLE_MAP, "Quran listed as cleanup-only, not an arrangeable style")
p = os.path.join(tempfile.mkdtemp(), "styles.json")
json.dump([{"id": "my_tarab2", "name_ar": "طرب تاني", "rhythm": "maqsum", "structure": "classic"}, {"id": "bad", "name_ar": "x", "rhythm": "nope", "structure": "classic"}], open(p, "w"), ensure_ascii=False)
ok(S.load_user_styles(p) == ["my_tarab2"] and "bad" not in S.STYLE_MAP, "user style added from JSON, bad rhythm rejected")
parts, _, _ = full_song_any("rast", "C", "my_tarab2", seed=3); ok(len(parts["lead"]) > 0, "user-added style generates")
print("ALL", n)
