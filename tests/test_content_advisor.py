import os, sys, tempfile, numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah.content_advisor import recommend
sr=22050; rng=np.random.default_rng(1); n=0
def ok(c,m):
    global n; n+=1; print(("PASS " if c else "FAIL ")+m)
    if not c: sys.exit(1)
def voice(f,t,vib=0): 
    ph=2*np.pi*np.cumsum(f*(1+vib*np.sin(2*np.pi*5.5*t))/sr); return sum(np.sin(k*ph)/k for k in range(1,8))
def sung():
    out=[]
    for fq in [293.7,329.6,349.2,293.7,261.6,293.7,329.6,293.7]:
        t=np.arange(int(0.7*sr))/sr; out.append(voice(fq,t,0.004)*np.hanning(len(t))**0.3*0.2)
    return np.concatenate(out*2)
def speech():
    out=[]
    for _ in range(26):
        d=rng.uniform(0.08,0.2); t=np.arange(int(d*sr))/sr
        f=rng.uniform(100,200)*(1+0.3*rng.standard_normal()*t/d)
        out.append(voice(f,t)*np.hanning(len(t))*0.2); out.append(np.zeros(int(rng.uniform(0.02,0.12)*sr)))
    return np.concatenate(out)
def music():
    t=np.arange(12*sr)/sr; y=np.zeros_like(t)
    for fq in [130.8,164.8,196,246.9,293.7,349.2]: y+=np.sin(2*np.pi*fq*t)*0.1
    y+=rng.standard_normal(len(t))*0.02*(np.sin(2*np.pi*2*t)>0.7); return y
def run(y):
    p=tempfile.mktemp(suffix=".wav"); sf.write(p,y.astype("float32"),sr); return recommend(p)
r=run(sung()); print(r["kind"],r["features"]); ok(r["kind"]=="sung_vocal" and "arrangement" in r["recommended"],"sung vocal -> arrangement+mix+master")
r=run(speech()); print(r["kind"],r["features"]); ok(r["kind"]=="speech" and r["recommended"]==["sound_eng"] and r["needs_user_answer"],"speech -> sound eng, asks which type")
r=run(music()); print(r["kind"],r["features"]); ok(r["kind"]=="music_full" and "arrangement" not in r["recommended"],"full music -> mix+master, no arrangement")
r=run(np.zeros(sr)); ok(r["kind"]=="unclear","too short -> unclear, asks")
r=run(rng.standard_normal(sr*8)*0.1); ok(r["kind"] in("unclear","speech") and r["confidence"]<0.7,"pure noise never confident sung/music")
print("ALL",n)
