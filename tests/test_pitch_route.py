"""Host-aware pitch-repair routing (his 9:03 + 9:04 notes): NewTone only where it exists,
engine baseline everywhere, clear Arabic message only in the FL-no-NewTone case, no
guessed names for other DAWs' tools."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import pitch_route as PR

n = 0
def ok(c, m):
    global n; n += 1; print(("PASS " if c else "FAIL ") + m)
    if not c: sys.exit(1)

# host detection
ok(PR.detect_host(explicit="FL Studio 21") == "fl_studio", "explicit host name from the wrapper wins")
ok(PR.detect_host(explicit="Cubase 13") == "other", "Cubase recognized as other -> no NewTone assumptions")
ok(PR.detect_host(explicit="Pro Tools") == "other", "Pro Tools -> other")
ok(PR.detect_host(explicit="") == "unknown" and PR.detect_host() == "unknown", "no info -> unknown")
ok(PR.detect_host(env={"BEATBOT_HOST": "FL Studio 2024"}) == "fl_studio", "env override works for tests/CLI")
ok(PR.normalize_host("fruityloops 12") == "fl_studio", "old FL name still matches")

# NewTone presence from the installed-plugin scan
ok(PR.newtone_present(["Serum", "NewTone", "Kontakt"]) , "finds NewTone in the scan")
ok(not PR.newtone_present(["Serum", "Kontakt"]) and not PR.newtone_present([]), "absent when not scanned")

# routing
r = PR.pitch_repair_route("fl_studio", True)
ok(r["route"] == "newtone" and r["message_ar"] is None, "FL + NewTone -> automation layer, no message needed")
r = PR.pitch_repair_route("fl_studio", False)
ok(r["route"] == "engine" and r["message_ar"] and "NewTone" in r["message_ar"] and "FL Studio" in r["message_ar"],
   "FL without NewTone -> engine now + clear Arabic load-NewTone message")
r = PR.pitch_repair_route("other", False)
ok(r["route"] == "engine" and r["message_ar"] is None, "other hosts -> engine silently, no NewTone talk")
r = PR.pitch_repair_route("unknown", False)
ok(r["route"] == "engine" and r["message_ar"] is None, "unknown host -> engine silently")
r = PR.pitch_repair_route("other", True)
ok(r["route"] == "engine" and r["message_ar"] is None, "NewTone found on a non-FL host is not driven (layer is FL-only)")

print("ALL", n)
