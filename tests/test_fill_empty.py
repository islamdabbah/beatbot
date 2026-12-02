"""Track-to-chat handoff (يعدّل) + region-aware 'empty section' fill (his 9:03 note).
Engine-side tests; the C++ button/UI handoff itself is untested (labelled in code)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import track_revise as T, maqam as MQ
from mixeldabbah.midi_engine import full_song_any

n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)

parts, bpm, _ = full_song_any("rast", "C", "classic_tarab", seed=7)
parts = {k: v for k, v in parts.items() if v}
BAR = 4 * 480

def in_maqam(ev, maqam="rast", root="C"):
    pcs = MQ.scale_pcs24(maqam, root)
    return all(snap_pc(e[0], root) in pcs for e in ev)

def snap_pc(p, root):
    # quarter-tone aware pitch-class in 24-TET units relative to C
    return int(round((p % 12) * 2))

# ---- handoff: pressing يعدّل opens the track in chat ----
r = T.open_track("lead", list(parts))
ok(r["status"] == "track_open" and r["track"] == "lead" and "ليد" in r["reply_ar"],
   "open_track: يعدّل on lead -> chat opens scoped to it, bot asks what to change")
r = T.open_track("nope", list(parts))
ok(r["status"] == "unknown_track", "open_track on a missing track -> honest not-found, no crash")

# ---- his exact example: fill empty intro bars with arpeggiated qanun ----
r = T.revise("الحتة الفاضية في الأول، حط فيها قانون يعريش", parts, "rast", "C", "classic_tarab", bpm, 7)
ok(r["status"] == "filled" and r["track"] == "qanun" and r["action"] == "fill_empty" and r["position"] == "intro",
   "'الحتة الفاضية في الأول، حط فيها قانون يعريش' -> qanun fill in the intro")
old_q = parts.get("qanun", [])
ok(all(r["parts"][k] == parts[k] for k in parts if k != "qanun"), "fill touches no other track")
new_ev = [e for e in r["parts"]["qanun"] if e not in old_q]
ok(all(e in r["parts"]["qanun"] for e in old_q), "existing qanun notes preserved")
ok(new_ev and all(0 <= e[3] < r["bars"] * BAR for e in new_ev), "added qanun notes only inside the first empty bars")
pcs = MQ.scale_pcs24("rast", "C")
ok(all(int(round((e[0] % 12) * 2)) in pcs for e in new_ev), "every added fill note sits on the rast/C quarter-tone grid")
ok("قانون" in r["reply_ar"] and "يعريش" in r["reply_ar"], "reply names the instrument and the arpeggio")

# ---- scoped track used when the message names no track ----
r = T.revise("اهدى", parts, "rast", "C", "classic_tarab", bpm, 7, scoped_track="lead")
ok(r["status"] == "revised" and r["track"] == "lead" and r["action"] == "simpler",
   "no track named inside an open track chat -> acts on the scoped track")

# ---- outro fill ----
r = T.revise("الآخر فاضي، حط وتريات", parts, "rast", "C", "classic_tarab", bpm, 7)
ok(r["status"] == "filled" and r["position"] == "outro" and r["track"] == "strings",
   "outro fill lands on strings at the song end")
old_s = parts.get("strings", [])
last = max(a + d for ev in parts.values() for _, _, d, a in ev)
added_s = [e for e in r["parts"]["strings"] if e not in old_s]
ok(added_s and all(e[3] >= last for e in added_s),
   "outro fill starts after the last existing note")

# ---- missing pieces -> asks, never guesses ----
r = T.revise("فيه حتة فاضية", parts, "rast", "C", "classic_tarab", bpm, 7)
ok(r["status"] == "ask_where" and r["parts"] == parts, "no position -> asks where, changes nothing")
r = T.revise("الحتة الفاضية في الأول", parts, "rast", "C", "classic_tarab", bpm, 7)
ok(r["status"] == "ask_instrument" and r["parts"] == parts, "no instrument and no scoped track -> asks which instrument")
r = T.revise("النص فاضي", parts, "rast", "C", "classic_tarab", bpm, 7)
ok(r["status"] == "ask_where" and r["parts"] == parts, "middle section: honestly says intro/outro only for now")

# ---- non-fill messages unaffected ----
r = T.revise("الباص مش حلو", parts, "rast", "C", "classic_tarab", bpm, 7)
ok(r["status"] == "revised" and r["track"] == next(k for k in parts if "bass" in k),
   "ordinary revise still routes normally")

print("ALL", n)
