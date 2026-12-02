import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah import track_revise as T, maqam as MQ
from mixeldabbah.midi_engine import full_song_any
n=0
def ok(c,m):
    global n; n+=1; print(("PASS " if c else "FAIL ")+m)
    if not c: sys.exit(1)
parts,bpm,_=full_song_any("hijaz","D","classic_tarab",seed=7); parts={k:v for k,v in parts.items() if v}
tr=list(parts); print(tr)
def others_same(r,t): return all(r["parts"][k]==parts[k] for k in parts if k!=t)
r=T.revise("الباص مش حلو",parts,"hijaz","D","classic_tarab",bpm,7)
ok(r["status"]=="revised" and r["track"]==next(k for k in tr if "bass" in k) and others_same(r,r["track"]) and r["parts"][r["track"]]!=parts[r["track"]],"'الباص مش حلو' regenerates ONLY the bass")
t=r["track"]; pcs=lambda ev:{p%12 for p,*_ in ev}
allowed={int(x)%12 for x in [ (MQ.NOTE_NAMES.index('D')+iv) for iv in MQ.MAQAMAT["hijaz"] if not iv%1]}
ok(pcs(r["parts"][t])<=allowed|pcs(parts[t]),"revised bass stays in hijaz/D pitch classes")
r=T.revise("الاورج زحمة اوي اهدى",parts,"hijaz","D","classic_tarab",bpm,7)
ok(r["status"]=="revised" and r["action"]=="simpler" and len(r["parts"][r["track"]])<len(parts[r["track"]]) and others_same(r,r["track"]),"organ too busy -> fewer notes, others untouched")
r=T.revise("الليد وطي",parts,"hijaz","D","classic_tarab",bpm,7); k=r["track"]
ok(r["action"]=="softer" and sum(e[1] for e in r["parts"][k])<sum(e[1] for e in parts[k]),"lead quieter")
r=T.revise("الباص اتخن اوكتاف",parts,"hijaz","D","classic_tarab",bpm,7)
ok(r["action"] in("octave_down",) and pcs(r["parts"][r["track"]])==pcs(parts[r["track"]]),"octave down keeps exact pitch classes")
r=T.revise("مش حلو",parts,"hijaz","D","classic_tarab",bpm,7); ok(r["status"]=="ask_track" and r["parts"]==parts,"no track named -> asks which, changes nothing")
r=T.revise("الباص",parts,"hijaz","D","classic_tarab",bpm,7); ok(r["status"]=="ask_what","track but no complaint -> asks what")
r=T.revise("التراك التاني مش حلو",parts,"hijaz","D","classic_tarab",bpm,7); ok(r["status"] in("revised","unchanged") and r["track"]==tr[1],"'التراك التاني' = 2nd track")
print("ALL",n)
