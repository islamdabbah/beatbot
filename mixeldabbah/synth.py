"""Rough audio preview renderer (honest preview only): additive organ-ish
synth + noise percussion. The real sound depends on the user's instrument
library - this just proves the MIDI plays musically."""
import numpy as np, wave, struct
import mido

SR = 22050

def _note_freq(m):
    return 440.0 * 2 ** ((m - 69) / 12)

def _render_note(buf, pitch, vel, t0, dur, organ=True):
    n0 = int(t0 * SR); n1 = min(len(buf), int((t0 + dur) * SR))
    if n1 <= n0: return
    t = np.arange(n1 - n0) / SR
    f = _note_freq(pitch)
    amp = (vel / 127.0) * 0.18
    env = np.minimum(1, t / 0.01) * np.minimum(1, (dur - t) / 0.05 + 1e-9).clip(0, 1)
    if organ:  # drawbar-ish: fundamental + 2nd/3rd harmonics
        sig = (np.sin(2*np.pi*f*t) + 0.6*np.sin(2*np.pi*2*f*t) + 0.3*np.sin(2*np.pi*3*f*t))
        sig *= amp * env
    else:  # percussion: filtered noise click
        rng = np.random.default_rng(int(t0*1000))
        sig = rng.standard_normal(len(t)) * amp * 2 * np.exp(-t * 40)
    buf[n0:n1] += sig

def midi_to_wav(mid_path, wav_path):
    mid = mido.MidiFile(mid_path)
    dur_total = mid.length + 1.0
    buf = np.zeros(int(dur_total * SR), dtype=np.float32)
    for tr in mid.tracks:
        t = 0.0
        active = {}
        bend = 0
        for msg in tr:
            t += mido.tick2second(msg.time, mid.ticks_per_beat,
                                  mido.bpm2tempo(96))
            if msg.type == "set_tempo":
                pass
            elif msg.type == "pitchwheel":
                bend = msg.pitch
            elif msg.type == "note_on" and msg.velocity > 0:
                active[(msg.channel, msg.note)] = (t, msg.velocity, bend)
            elif msg.type in ("note_off",) or (msg.type == "note_on" and msg.velocity == 0):
                k = (msg.channel, msg.note)
                if k in active:
                    st, vel, b = active.pop(k)
                    cents = (b / 8192.0) * 200  # +/-2 semitone range
                    _render_note(buf, msg.note * 2 ** (cents/1200), vel, st, t - st,
                                 organ=(msg.channel != 9))
    peak = np.max(np.abs(buf)) or 1.0
    buf = buf / peak * 0.9
    with wave.open(wav_path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(x * 32767)) for x in buf))
    return wav_path
