"""Expressive MIDI controller lanes for oriental-organ-style performance:
pitch bend slides (into notes), mod wheel vibrato (CC1), expression swells
(CC11), sustain pedal (CC64), portamento (CC65 on, CC5 time).
"""
import random

def lead_controllers(events, seed=11, pcs24=None):
    """Given lead note events (pitch, vel, dur, at), build CC/bend lane:
    - slide into ~40% of notes from the nearest lower SCALE degree (bend ramp;
      when pcs24 is given the slide never starts outside the maqam)
    - vibrato (CC1) swells on long notes
    - expression (CC11) phrase swells
    Returns list of (time, kind, value) kind in {"bend","cc1","cc11","cc64","cc65"}.
    """
    rng = random.Random(seed)
    cc = []
    for p, v, d, t in events:
        if rng.random() < 0.4 and d >= 240:
            drop = 1
            if pcs24 is not None:
                q = int(round(p * 2)); drop = 0
                for dd in range(2, 5):                      # 1..2 semitones down (bend range limit), nearest lower degree
                    if (q - dd) % 24 in pcs24:
                        drop = dd / 2.0; break
            if drop:
                # slide in from the lower scale degree over ~120 ticks
                cc.append((t, "cc65", 127))
                cc.append((t, "bend", -int(drop * 4096)))
                steps = 4
                for i in range(1, steps + 1):
                    cc.append((t + i * 30, "bend", -int(drop * 4096 * (1 - i / steps))))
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
