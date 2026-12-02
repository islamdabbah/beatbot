import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah.assets import match_roles, scan_kontakt, match_assets

n = 0
def ok(cond, label):
    global n
    assert cond, f"FAIL {label}"
    n += 1; print("PASS", label)

ok(match_roles("طبلة صاجات loop") == {"tabla": 1, "sajat": 1}, f"Arabic names matched ({match_roles('طبلة صاجات loop')})")
ok(set(match_roles("Oud_Library_Vol2")) == {"oud"}, f"English name matched ({match_roles(chr(39)+chr(79)+chr(117)+chr(100)+chr(95)+chr(76)+chr(105)+chr(98)+chr(114)+chr(97)+chr(114)+chr(121)+chr(95)+chr(86)+chr(111)+chr(108)+chr(50)+chr(39))})")
ok(match_roles("مزمار و ناي") == {"mizmar": 1, "ney": 1}, f"Arabic folk instruments ({match_roles('مزمار و ناي')})")
ok(match_roles("random_noise_123") == {}, "no false positives")

with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, "Arabic Oud Library"))
    open(os.path.join(d, "Arabic Oud Library", "عود شرقي.nki"), "wb").write(b"x")
    os.makedirs(os.path.join(d, "Strings"))
    open(os.path.join(d, "Strings", "Orchestral Strings.nki"), "wb").write(b"x")
    open(os.path.join(d, "notes.txt"), "w").write("x")
    ks = scan_kontakt([d])
    ok(len(ks) == 2, "2 kontakt instruments indexed, txt ignored")
    ok(ks[0]["roles"] or ks[1]["roles"], "role guessed from name/folder")
    ok(all(k["kind"] == "kontakt" and k["role_guess"] for k in ks), "role guess flagged as guess")

    samples = [
        {"path": os.path.join(d, "طبلة.wav"), "type": "one-shot percussive", "bpm": None, "error": None},
        {"path": os.path.join(d, "sajat_hit.wav"), "type": "one-shot percussive", "bpm": None, "error": None},
        {"path": os.path.join(d, "broken.wav"), "error": "unreadable"},
    ]
    m = match_assets([("oud", "لحن رئيسي"), ("tabla", "إيقاع")], kontakt=ks, samples=samples)
    ok(m["oud"]["candidates"][0]["kind"] == "kontakt", "kontakt instrument ranks first for oud")
    ok(m["tabla"]["candidates"][0]["name"] == "طبلة", "Arabic sample matched for tabla")
    ok(all(c["name"] != "broken" for r in m.values() for c in r["candidates"]), "broken samples never suggested")
    m2 = match_assets([("piano", "هارموني")], kontakt=ks, samples=samples)
    ok(m2["piano"]["candidates"] == [], "missing role stays empty, never faked")
print("ALL", n)
