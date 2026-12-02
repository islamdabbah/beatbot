"""Style-capture: learn a playing feel (timing, swing, velocity curve, ornaments)
from a recorded MIDI performance (played or transcribed from humming) and apply
it to generated parts. Hummed audio -> MIDI via basic-pitch first, then same path."""
import random

def extract_feel(events, grid=120):
    """events: [(pitch, vel, dur, start_ticks)]. Returns a feel profile:
    mean timing offset from grid, timing std, swing ratio (offbeat/onbeat ratio),
    velocity curve (mean vel per 16th position), trill density, slide count."""
    import statistics
    offsets, vels_by_pos, onbeat, offbeat, trills, slides = [], {}, 0, 0, 0, 0
    prev = {}
    for p, v, d, t in events:
        nearest = round(t / grid) * grid
        offsets.append(t - nearest)
        pos = round(t / grid) % 16
        vels_by_pos.setdefault(pos, []).append(v)
        if pos % 4 == 0: onbeat += 1
        else: offbeat += 1
        k = (p, nearest)
        if k in prev and t - prev[k] < grid: trills += 1
        prev[k] = t
    timing_std = statistics.pstdev(offsets) if len(offsets) > 1 else 0.0
    timing_mean = statistics.mean(offsets) if offsets else 0.0
    vel_curve = {pos: int(sum(vs) / len(vs)) for pos, vs in vels_by_pos.items()}
    swing = (offbeat / onbeat) if onbeat else 0.0
    return {"timing_mean": timing_mean, "timing_std": timing_std, "swing": swing,
            "vel_curve": vel_curve, "trill_density": trills / max(1, len(events)),
            "note_count": len(events)}

def apply_feel(events, feel, strength=1.0, seed=42):
    """Shift generated events toward the captured feel."""
    rng = random.Random(seed)
    out = []
    for p, v, d, t in events:
        pos = round(t / 120) % 16
        target_vel = feel["vel_curve"].get(pos)
        nv = v if target_vel is None else int(v * (1 - strength) + target_vel * strength)
        shift = feel["timing_mean"] * strength + rng.gauss(0, feel["timing_std"] * strength)
        out.append((p, max(1, min(127, nv)), d, int(t + shift)))
    return out
