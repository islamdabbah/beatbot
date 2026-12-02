"""Expressive MIDI controller lanes for oriental-organ-style performance:
pitch bend slides (into notes), mod wheel vibrato (CC1), expression swells
(CC11), sustain pedal (CC64), portamento (CC65 on, CC5 time).
"""
import random

def lead_controllers(events, seed=11):
    """Given lead note events (pitch, vel, dur, at), build CC/bend lane:
    - slide into ~40% of notes from a semitone below (bend ramp)
    - vibrato (CC1) swells on long notes
    - expression (CC11) phrase swells
    Returns list of (time, kind, value) kind in {"bend","cc1","cc11","cc64","cc65"}.
    """
    rng = random.Random(seed)
    cc = []
    for p, v, d, t in events:
        if rng.random() < 0.4 and d >= 240:
            # slide in from -1 semitone over ~120 ticks
            cc.append((t, "cc65", 127))
            cc.append((t, "bend", -4096))
            steps = 4
            for i in range(1, steps + 1):
                cc.append((t + i * 30, "bend", int(-4096 * (1 - i / steps))))
            cc.append((t + steps * 30 + 90, "cc65", 0))
        if d >= 480:
            # vibrato swell on long notes
            cc.append((t + d // 3, "cc1", rng.randint(50, 90)))
            cc.append((t + d - 60, "cc1", 0))
        # expression follows velocity arc
        cc.append((t, "cc11", min(127, v + 20)))
    return cc

def chord_controllers(bar_ticks, bars, seed=13):
    """Sustain pedal per bar (down at bar start, up just before next)."""
    cc = []
    for b in range(bars):
        cc.append((b * bar_ticks, "cc64", 127))
        cc.append(((b + 1) * bar_ticks - 30, "cc64", 0))
    return cc
