import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, soundfile as sf
from mixeldabbah.samples import scan_library, analyze_sample

n = 0
def ok(cond, label):
    global n
    assert cond, f"FAIL {label}"
    n += 1; print("PASS", label)

sr = 22050
def hit(path, freq=3000, dur=0.3):
    t = np.arange(int(sr*dur))/sr
    y = (np.random.rand(len(t))-0.5) * np.exp(-t*40) + 0.3*np.sin(2*np.pi*freq*t)*np.exp(-t*50)
    sf.write(path, y, sr)

def drum_loop(path, bpm=100, bars=2):
    dur = 60/bpm*4*bars; t = np.arange(int(sr*dur))/sr
    y = np.zeros(len(t))
    for k in range(int(dur*bpm/60*2)):  # 8th hits
        s = int(k*60/bpm/2*sr)
        y[s:s+800] += (np.random.rand(800)-0.5)*np.exp(-np.arange(800)/100)
    sf.write(path, y, sr)

def melody_loop(path, root=62, bpm=96, bars=2):  # hijaz D-ish line
    scale = [0,1,4,5,7,8,10]
    dur_bar = 60/bpm*4; t_all = []
    y = np.zeros(int(sr*dur_bar*bars))
    for b in range(bars*4):
        f = 440*2**(((root+scale[b%7])-69)/12)
        t = np.arange(int(sr*dur_bar/4))/sr
        s = int(b*sr*dur_bar/4)
        y[s:s+len(t)] += 0.6*np.sin(2*np.pi*f*t)*np.exp(-t*1.5)
    sf.write(path, y, sr)

with tempfile.TemporaryDirectory() as d:
    hit(os.path.join(d, "sajat_hit.wav"))
    drum_loop(os.path.join(d, "drumloop.wav"))
    melody_loop(os.path.join(d, "oud_lick.wav"))
    sf.write(os.path.join(d, "empty.wav"), np.zeros(10), sr)
    open(os.path.join(d, "broken.wav"), "wb").write(b"not audio")
    lib = scan_library([d])
    by = {os.path.basename(s["path"]): s for s in lib["samples"]}
    ok(lib["count"] == 5, "all 5 files indexed")
    ok(lib["unreadable"] == 2 and by["broken.wav"]["error"] and by["empty.wav"]["error"], "broken and empty files reported, not skipped silently")
    ok(by["sajat_hit.wav"]["type"] == "one-shot percussive", f"short noisy hit -> one-shot percussive ({by['sajat_hit.wav']['type']})")
    ok("loop percussive" == by["drumloop.wav"]["type"], f"drum loop classified ({by['drumloop.wav']['type']})")
    ok(by["drumloop.wav"]["bpm"] and 90 <= by["drumloop.wav"]["bpm"] <= 110, f"drum loop bpm est ~100 ({by['drumloop.wav']['bpm']})")
    mq = by["oud_lick.wav"]["maqam"]
    ok(mq and mq[0][0] in ("hijaz", "nahawand", "nikriz") and mq[0][1] == "D", f"melodic loop maqam candidates ({mq[:1]})")
    ok(by["empty.wav"]["error"] == "empty", "empty file flagged as empty, not classified as music")
    idx = os.path.join(d, "index.json")
    lib2 = scan_library([d], index_path=idx)
    ok(os.path.exists(idx) and lib2["count"] == 5, "index JSON written")
print("ALL", n)
