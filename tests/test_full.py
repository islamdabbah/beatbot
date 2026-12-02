import sys, os, tempfile, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah.maqam import MAQAMAT, FAMILIES, maqam_scale, scale_note_names, list_maqamat
from mixeldabbah.midi_engine import full_song_any, parts_to_midi
from mixeldabbah.styles import STYLE_MAP
from mixeldabbah import presets, feel as feelmod, ensemble, tashreeq
from mixeldabbah.synth import midi_to_wav

results = []
skips = []
def check(name, cond, note=""):
    results.append((name, bool(cond), note))
def skip(name, note=""):
    skips.append((name, note))

# 1. all 51 scales x 12 roots build correctly
NOTES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
bad = []
for name in MAQAMAT:
    for root in NOTES:
        try:
            sc = maqam_scale(name, root, 4)
            if len(sc) < 5 or any(sc[i] >= sc[i+1] for i in range(len(sc)-1)):
                bad.append((name, root, "bad scale"))
        except Exception as e:
            bad.append((name, root, repr(e)[:40]))
check("51 scales x 12 roots build", not bad, f"{len(bad)} failures" if bad else "612 builds OK (pentatonic/blues/whole-tone = 5-6 notes, by design)")

# 2. spot-check spellings
check("hijaz D = D Eb F# G A Bb C", [n for n,_ in scale_note_names('hijaz','D')] == ['D','D#','F#','G','A','A#','C'])
check("kurd G = G Ab Bb C D Eb F", [n for n,_ in scale_note_names('kurd','G')] == ['G','G#','A#','C','D','D#','F'])

# 3. all 30 styles generate full songs
fails = []
for sid, st in STYLE_MAP.items():
    try:
        parts, bpm, _ = full_song_any('hijaz' if st.family=='oriental' else 'dorian', 'D', sid)
        if sum(len(v) for v in parts.values()) < 100 or len(parts) < 3:
            fails.append(sid)
    except Exception as e:
        fails.append(f"{sid}:{e!r:.40}")
check("30 styles generate full songs", not fails, str(fails) if fails else "30/30 OK")

# 4. ensemble detection on generated songs (subset, root+family must match)
FAM = {'hijaz': ['hijaz','hijazkar','shadd_araban','shahnaz','suzidil','zanjaran','phrygian_dominant','hijazkar_kurd'],
       'kurd': ['kurd','phrygian'], 'nahawand': ['nahawand','aeolian','nahawand_murassa'],
       'ionian': ['ionian','ajam','lydian','mixolydian']}
det_ok, det_bad = 0, []
tmp = tempfile.mkdtemp()
for maq in ['hijaz','kurd','nahawand','ionian']:
    parts, bpm, _ = full_song_any(maq, 'D', 'classic_tarab' if maq != 'ionian' else 'pop')
    fp = os.path.join(tmp, f"{maq}.mid")
    parts_to_midi(parts, bpm=bpm)['FULL_mix'].save(fp)
    top = ensemble.ensemble(fp)['top'][0]
    if top[1] == 'D' and top[0] in FAM[maq]: det_ok += 1
    else: det_bad.append((maq, top))
check("ensemble detects maqam family+root from MIDI", det_ok == 4, f"{det_ok}/4 {det_bad}")

# 5. tashreeq on real kontakt image (local asset on his PC; SKIP when absent, never fake)
img = '/downloads/image-3bb0131c.jpg'
if os.path.exists(img):
    out_png = os.path.join(tempfile.mkdtemp(), 'tashreeq_test.png')
    r = tashreeq.annotate(img, 'kurd', 'G', out_png)
    check("tashreeq annotates kontakt image", os.path.exists(out_png) and r, str(r)[:60])
else:
    skip("tashreeq annotates kontakt image", "test image not on this machine (his PC asset)")

# 6. presets + feel
tmp2 = tempfile.mkdtemp()
presets.save_preset("t", {"maqam":"kurd","root":"G"}, path=tmp2)
check("preset save/load", presets.load_preset("t", path=tmp2)["config"]["maqam"] == "kurd")
from mixeldabbah.midi_engine import humanize
base = [(60, 90, 480, i*240) for i in range(16)]
f = feelmod.extract_feel(humanize(base, seed=7))
out = feelmod.apply_feel(base, f, strength=1.0, seed=1)
check("feel capture + apply", f["timing_std"] > 0 and any(o[3] != b[3] for o, b in zip(out, base)))

# 7. audio render + loudness (mix/master pipeline) — renders the FRESH hijaz midi from section 4
fresh_mid = os.path.join(tmp, "hijaz.mid")
try:
    import pyloudnorm as pyln, soundfile as sf
    fresh_wav = os.path.join(tmp, 'ens_test2.wav')
    midi_to_wav(fresh_mid, fresh_wav)
    y, sr = sf.read(fresh_wav)
    meter = pyln.Meter(sr)
    loud = meter.integrated_loudness(y)
    check("audio render + loudness analysis", loud < 0, f"{loud:.1f} LUFS")
except Exception as e:
    check("audio render + loudness analysis", False, repr(e)[:60])

# 8. CLI end-to-end
env = dict(os.environ, PYTHONPATH='.')
r1 = subprocess.run([sys.executable, '-m', 'mixeldabbah', 'scales'], capture_output=True, text=True, env=env)
r2 = subprocess.run([sys.executable, '-m', 'mixeldabbah', 'song', '--maqam', 'rast', '--root', 'C', '--style', 'saidi', '--out', tmp], capture_output=True, text=True, env=env)
r3 = subprocess.run([sys.executable, '-m', 'mixeldabbah', 'detect', fresh_mid], capture_output=True, text=True, env=env)
check("CLI scales", r1.returncode == 0 and "51" in r1.stdout)
check("CLI song", r2.returncode == 0 and "تراك" in r2.stdout)
check("CLI detect", r3.returncode == 0 and ("hijaz" in r3.stdout or "shadd_araban" in r3.stdout or "hijazkar" in r3.stdout), (r3.stdout + r3.stderr)[:80])

# 13. audio -> MIDI transcription (basic-pitch, offline ONNX) + maqam detection
def t_transcribe():
    from mixeldabbah.audio2midi import transcribe_to_pitches
    from mixeldabbah.analysis import detect_maqam
    _, pitches = transcribe_to_pitches(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output", "kurd_G_maqsum_preview.wav"))
    top = detect_maqam(pitches, top=1)
    check("transcribe audio->midi + detect", top and top[0][0] == "kurd" and top[0][1] == "G",
          str(top[0] if top else "none"))
t_transcribe()

# 14-15. channel-school styles + guide
from mixeldabbah.midi_engine import full_song_any
try:
    ok_styles = True
    for sid in ("wagdy_pop", "tamer_ballad", "sasa_mahragan", "karem_maqsum", "negm_layered", "elabd_shaabi", "hosny_pop"):
        parts, bpm, struct = full_song_any("kurd", "D", sid, seed=1)
        total = sum(len(v) for v in parts.values())
        if total < 50: ok_styles = False
    check("channel styles compose (7 styles)", ok_styles)
except Exception as e:
    check("channel styles compose (7 styles)", False, str(e))
try:
    from mixeldabbah.channel_school import school_guide
    g = school_guide("tamer_ballad")
    check("school guide", "Tamer Ashour" in g and "ماستر" in g)
except Exception as e:
    check("school guide", False, str(e))

# 16. dialect classify + style suggest
try:
    from mixeldabbah.dialect_detect import classify_lyrics, suggest_style
    d1, _, _ = classify_lyrics("عايزك تيجي بقى خالص ليه كده")
    d2, _, _ = classify_lyrics("شلونك مو خوش اكو كلش")
    d3, _, _ = classify_lyrics("وينك ابي شوي الحين")
    s1 = suggest_style(bpm=135, rhythm="saidi")
    s2 = suggest_style(dialect="levant", bpm=120)
    check("dialect classify", d1 == "egyptian" and d2 == "iraqi" and d3 == "khaleeji",
          f"{d1},{d2},{d3}")
    check("style suggest", s1 == "sasa_mahragan" and s2 == "levant_dabke", f"{s1},{s2}")
except Exception as e:
    check("dialect classify", False, str(e))
    check("style suggest", False, str(e))

# 17. complete arrangement around a melody
try:
    from mixeldabbah.dialect_detect import complete_arrangement
    evs = [(60 + (i % 7), 90, 240, i * 240) for i in range(24)]
    parts, bpm, struct = complete_arrangement(evs, "kurd", "D", "hosny_pop", seed=1)
    check("complete arrangement", "lead_melody" in parts and "bass" in parts and len(parts) >= 4,
          f"{len(parts)} parts")
except Exception as e:
    check("complete arrangement", False, str(e))

# 18. signature profiles + new signature styles
try:
    from mixeldabbah.signature_profiles import SIGNATURE_PROFILES, profile_guide
    g = profile_guide("ghenea")
    check("signature profiles (15)", len(SIGNATURE_PROFILES) == 15 and "vocal" in g)
except Exception as e:
    check("signature profiles (15)", False, str(e))
try:
    ok = True
    for sid in ("metro_trap", "dre_westcoast", "finneas_pop"):
        parts, bpm, _ = full_song_any("kurd", "C", sid, seed=1)
        if sum(len(v) for v in parts.values()) < 50: ok = False
    check("signature styles compose (3)", ok)
except Exception as e:
    check("signature styles compose (3)", False, str(e))

try:
    from mixeldabbah.egypt_profiles import EGYPT_PROFILES, egypt_guide
    from mixeldabbah.styles import STYLE_MAP as _SM
    okk = len(EGYPT_PROFILES) == 34 and all(s in _SM for p in EGYPT_PROFILES.values() for s in p["genre_defaults"])
    check("egypt profiles (34) map to real styles", okk and "هاني محروس" in egypt_guide("hany_mahrous"))
except Exception as e:
    check("egypt profiles (34) map to real styles", False, str(e))

passed = sum(1 for _, ok, _ in results if ok)
for name, ok, note in results:
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({note})" if note else ""))
for name, note in skips:
    print(f"SKIP  {name}" + (f"  ({note})" if note else ""))
print(f"\nSCOREBOARD: {passed}/{len(results)} passed, {len(skips)} skipped")
sys.exit(1 if passed < len(results) else 0)   # CI must not hide a FAIL behind a green step
