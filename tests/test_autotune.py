import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import autotune as A
n=0
def ok(c,m):
    global n; n+=1; print(("PASS " if c else "FAIL ")+m)
    if not c: sys.exit(1)
s=A.setting("ajam","C") if "ajam" in __import__("mixeldabbah.maqam",fromlist=["x"]).MAQAMAT else None
ok(s and s["exact"] and s["scale"]=="Major" and s["key"]=="C","ajam on C == Major (exact)")
s=A.setting("nahawand","A"); print(s["scale"],s["notes_on"]); ok(s["exact"] and s["scale"] in("Minor (natural)","Harmonic Minor") ,"nahawand on A is a standard 12-tone scale")
s=A.setting("kurd","D"); ok(s["exact"] and s["scale"]=="Phrygian" and s["notes_on"]==["D","D#","F","G","A","A#","C"],"kurd on D == Phrygian, notes right")
s=A.setting("hijaz","D"); ok(not s["exact"] and s["notes_on"]==["D","D#","F#","G","A","A#","C"] and not s["quarter_tone_degrees"],"hijaz on D: custom mask, no quarter tones")
s=A.setting("rast","C"); ok(not s["exact"] and s["quarter_tone_degrees"] and "ربع تون" in s["text_ar"] and "E" not in s["notes_on"],"rast: E half-flat NOT enabled, quarter tone warning shown")
ok(A.from_gate_result({"status":"disagree"})["ready"] is False,"no setting when estimators disagree")
ok(A.from_gate_result({"status":"agree","maqam":"hijaz","root":"D"})["ready"],"ready on agree")
print("ALL",n)
