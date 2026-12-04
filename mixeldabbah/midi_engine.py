"""Per-part MIDI generation with quarter tones + oriental humanization.

Quarter-tone strategy (tested): semitone notes on channel 0; notes needing
+50 cents go on channel 1 with RPN pitch-bend range +/-2 semitones and a
bend of +2048 (exactly 50 cents). GM-compatible players honor this.
Humanization: timing jitter, velocity arcs, phrase breathing, oriental
ornaments (trills, mordents, slides), organ-style voicing, pedal bass.
"""
import random
import zlib
import mido

TPQ = 480
BEND_QUARTER = 2048  # +50 cents at +/-2 semitone range
CH_MAIN, CH_QUARTER, CH_BASS, CH_DRUM = 0, 1, 2, 9
DRUM_PARTS = ("rhythm", "perc", "hihat", "daff")

def _set_bend_range(track, ch, semitones=2):
    track.append(mido.Message("control_change", control=101, value=0, channel=ch, time=0))
    track.append(mido.Message("control_change", control=100, value=0, channel=ch, time=0))
    track.append(mido.Message("control_change", control=6, value=semitones, channel=ch, time=0))
    track.append(mido.Message("control_change", control=38, value=0, channel=ch, time=0))

def _note_abs_events(ch, pitch, vel, dur, t):
    """Absolute-time event tuples for one note (with quarter bend handling).
    Priorities at equal times: note_off (0) < new bend set (2) < note_on (3).
    There is deliberately NO bend reset at note end: bends are channel-wide, quarter
    notes share a channel across parts, and every quarter bend is the same +50 cents, so
    a mid-sustain reset from an ending note would drop a still-sounding note by 50 cents
    (and at equal ticks clobber a starting note's own bend, depending on insertion order -
    the CI 9b620b1 flake: sikah B G-quarter sounded as G-natural). The bend is simply set
    again before every quarter note_on; natural notes live on a different channel."""
    quarter = (pitch % 1) != 0
    base = int(pitch)
    if quarter:
        return [(t, 2, ("pitchwheel", ch, BEND_QUARTER)),
                (t, 3, ("note_on", ch, base, vel)),
                (t + dur, 0, ("note_off", ch, base, 0))]
    return [(t, 3, ("note_on", ch, base, vel)),
            (t + dur, 0, ("note_off", ch, base, 0))]

def _flush(track, ops):
    """ops: list of (abs_time, priority, payload). Emit with correct deltas."""
    ops.sort(key=lambda e: (e[0], e[1]))
    last = 0
    for t, _, payload in ops:
        dt = t - last
        last = t
        kind = payload[0]
        if kind == "note_on":
            track.append(mido.Message("note_on", channel=payload[1], note=payload[2], velocity=payload[3], time=dt))
        elif kind == "note_off":
            track.append(mido.Message("note_off", channel=payload[1], note=payload[2], velocity=0, time=dt))
        elif kind == "pitchwheel":
            track.append(mido.Message("pitchwheel", channel=payload[1], pitch=payload[2], time=dt))
        else:
            track.append(mido.Message("control_change", channel=payload[1], control=payload[2], value=payload[3], time=dt))

# ---------- humanization ----------

def humanize(events, seed=None, timing_std=9, vel_std=9, legato=True):
    """events: list of (pitch, vel, dur, at). Returns humanized list.
    Timing jitter in ticks, velocity jitter, slight legato overlap."""
    rng = random.Random(seed)
    out = []
    for p, v, d, t in events:
        tj = max(0, t + int(rng.gauss(0, timing_std)))
        vj = max(35, min(120, v + int(rng.gauss(0, vel_std))))
        dj = d + (int(rng.uniform(4, 18)) if legato else 0)
        out.append((p, vj, dj, tj))
    return out

def phrase_velocity(bar_in_phrase, base=88):
    """Gentle phrase arc: rise to middle, fall at end (breathing)."""
    arc = [0.88, 0.97, 1.05, 1.0, 0.95, 1.08, 1.0, 0.82]
    return int(base * arc[bar_in_phrase % 8])

def add_trill(events, pitch, at, total_dur, upper, seed=None):
    """Fast alternation with upper neighbor over total_dur."""
    rng = random.Random(seed)
    step = TPQ // 8
    out, t = [], at
    main = True
    while t < at + total_dur - step:
        d = int(step * rng.uniform(0.8, 0.98))
        out.append((pitch if main else upper, rng.randint(78, 100), d, t))
        t += step
        main = not main
    return out

def add_slide(track_events, from_pitch, to_pitch, at, dur, ch):
    """Glissando: pitch bend ramp then reset (semitone slides)."""
    steps = 6
    bend_total = int((to_pitch - from_pitch) * 4096)
    for i in range(steps):
        b = int(bend_total * i / (steps - 1))
        track_events.append((at + i * (dur // steps), ("pitch", ch, b)))
    track_events.append((at + dur, ("pitch", ch, 0)))

# ---------- composition ----------

def compose(maqam_name, root, octave, progression, rhythm, bars, bpm=96,
            seed=7, lead_style="organ"):
    """Returns dict of part -> event list (pitch, vel, dur, at) + meta."""
    from .maqam import maqam_scale, maqam_chords, RHYTHMS, DRUMS
    rng = random.Random(seed)
    scale = maqam_scale(maqam_name, root, octave)
    chords = maqam_chords(maqam_name, root, octave)
    bar = TPQ * 4
    step16 = bar // 16

    chord_ev, bass_ev, drum_ev, lead_ev = [], [], [], []

    for b in range(bars):
        t0 = b * bar
        deg = progression[b % len(progression)]
        chord = chords[(deg - 1) % len(chords)]
        vel = phrase_velocity(b, 82)
        # organ voicing: root+triad mid register, sustained, slight stagger
        for j, p in enumerate(chord["pitches"]):
            chord_ev.append((p, vel - 6, bar - 30, t0 + j * 14))
        # double root an octave down (organ pedal feel in right hand)
        chord_ev.append((chord["pitches"][0] - 12, vel - 14, bar - 30, t0 + 6))
        # bass pedal: long root, fifth pickup before bar 1 of phrase
        r = scale[(deg - 1) % len(scale)] - 24
        f = chord["pitches"][2] - 24
        bass_ev.append((r, 92, bar - 60, t0))
        if b % 2 == 1:
            bass_ev.append((f, 78, step16 * 2, t0 + bar - step16 * 2))
        # drums
        for drum, st in RHYTHMS[rhythm]:
            acc = 112 if st in (0, 8) else 84
            drum_ev.append((DRUMS[drum], acc, step16, t0 + st * step16))
        # lead: motif-based melody on the maqam with ornaments
        lead_part, _deg = _lead_line(scale, t0, bar, b, rng, start_deg=0 if b == 0 else _deg)
        lead_ev += lead_part

    return {
        "chords": humanize(chord_ev, seed + 1, timing_std=6, vel_std=5),
        "bass": humanize(bass_ev, seed + 2, timing_std=5, vel_std=4),
        "rhythm": humanize(drum_ev, seed + 3, timing_std=4, vel_std=7),
        "lead": humanize(lead_ev, seed + 4, timing_std=11, vel_std=10),
    }

def _lead_line(scale, t0, bar, bar_idx, rng, start_deg=0, register_shift=0, sec_name="verse", sec_idx=0):
    """Oriental phrase with section-aware register, density, and motif variation."""
    evs = []
    n = len(scale)
    deg = rng.randint(0, min(3, n - 1)) if bar_idx % 4 == 0 else start_deg
    pos = t0
    phrase_end = (bar_idx % 4 == 3)
    # Vary rhythm weights across sections so verse/chorus/bridge/outro feel distinct
    if sec_name in ("chorus", "hook", "refrain"):
        dur_opts, wts = [TPQ // 2, TPQ, TPQ * 2], [6, 3, 1]
        base_vel = 102
    elif sec_name in ("intro", "outro", "fill"):
        dur_opts, wts = [TPQ, TPQ * 2], [4, 4]
        base_vel = 84
    else:
        dur_opts, wts = [TPQ // 2, TPQ, TPQ * 2], [4 + (sec_idx % 2), 3, 2]
        base_vel = 94
    while pos < t0 + bar:
        d_choice = rng.choices(dur_opts, weights=wts)[0]
        if phrase_end and pos >= t0 + bar - TPQ:
            break  # breathing rest at phrase end
        p = scale[deg % n] + (12 if deg >= n else 0) + register_shift
        vel = phrase_velocity(bar_idx, base_vel) + rng.randint(-6, 6)
        if d_choice >= TPQ * 2 and rng.random() < 0.7:
            upper = scale[(deg + 1) % n] + (12 if deg + 1 >= n else 0) + register_shift
            trill = add_trill([], p, pos, d_choice - TPQ // 2, upper, rng.random())
            evs.extend(trill)
            evs.append((p, vel - 10, TPQ // 2 - 20, pos + d_choice - TPQ // 2))
        else:
            evs.append((p, vel, d_choice - 24, pos))
        bias = [1, 3, 1, 5, 2] if (sec_idx % 2 == 0) else [2, 5, 1, 3, 1]
        move = rng.choices([-2, -1, 0, 1, 2], weights=bias)[0]
        deg = max(0, min(n + 2, deg + move))
        pos += d_choice
    return evs, deg

# ---------- export ----------

CC_MAP = {"cc1": 1, "cc11": 11, "cc64": 64, "cc65": 65}

def default_expression_lanes(parts, maqam=None, root=None):
    """Human-performance lanes: slides/vibrato/expression on the lead, sustain
    pedal on sustained parts. Pass cc_lanes={} to turn it off.
    With maqam/root the slide-into-note ornament starts on a scale degree only."""
    from .controllers import lead_controllers, chord_controllers
    from .maqam import scale_pcs24
    lanes = {}
    pcs = scale_pcs24(maqam, root) if maqam else None
    if parts.get("lead"):
        lanes["lead"] = lead_controllers(parts["lead"], pcs24=pcs)
    bar = TPQ * 4
    for nm in ("harmony", "chords"):
        evs = parts.get(nm)
        if evs:
            end = max(t + d for _, _, d, t in evs)
            lanes[nm] = chord_controllers(bar, int(end // bar) + 1)
    return lanes

def parts_to_midi(parts, bpm=96, names_ar=None, cc_lanes=None, maqam=None, root=None):
    """Build one combined MIDI (multi-channel) + one file per part.
    cc_lanes: optional {part: [(time, kind, value)]} with kind in
    {"bend","cc1","cc11","cc64","cc65"}. Returns {name: MidiFile}."""
    tempo = mido.bpm2tempo(bpm)
    files = {}
    chan_map = {"chords": (CH_MAIN, CH_QUARTER), "lead": (CH_MAIN, CH_QUARTER),
                "bass": (CH_BASS, 7), "rhythm": (CH_DRUM, CH_DRUM),
                "harmony": (3, 5), "strings": (4, 6), "perc": (CH_DRUM, CH_DRUM),
                "bass_808": (8, 10), "stab": (3, 5), "qanun": (3, 5), "accordion": (3, 5), "pad": (4, 6),
                "hihat": (CH_DRUM, CH_DRUM), "daff": (CH_DRUM, CH_DRUM)}
    programs = {"chords": 16, "lead": 16, "bass": 33, "harmony": 23, "strings": 48,
                "bass_808": 38, "stab": 80, "qanun": 46, "accordion": 21, "pad": 89}  # GM programs (qanun ~ harp: closest GM)
    if cc_lanes is None:
        cc_lanes = default_expression_lanes(parts, maqam=maqam, root=root)

    def build_track(tr, name, evs, ccs, tempo):
        ch, chq = chan_map[name]
        tr.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
        if name not in DRUM_PARTS:
            _set_bend_range(tr, ch)
            _set_bend_range(tr, chq)
            tr.append(mido.Message("program_change", channel=ch, program=programs[name], time=0))
            tr.append(mido.Message("program_change", channel=chq, program=programs[name], time=0))
        ops = []
        for p, v, d, t in evs:
            c = CH_DRUM if name in DRUM_PARTS else (chq if (p % 1) != 0 else ch)
            ops.extend(_note_abs_events(c, p, v, d, t))
        for t, kind, v in ccs:
            if kind == "bend":
                ops.append((t, 0, ("pitchwheel", ch, v)))
            else:
                ops.append((t, 0, ("cc", ch, CC_MAP[kind], v)))
        _flush(tr, ops)
        tr.append(mido.MetaMessage("end_of_track", time=TPQ))

    for name, evs in parts.items():
        mid = mido.MidiFile(ticks_per_beat=TPQ)
        tr = mido.MidiTrack()
        mid.tracks.append(tr)
        label = f"{name} - {names_ar.get(name,'')}" if names_ar else name
        # MIDI meta text is latin-1: keep ASCII name; Arabic labels ship in README
        tr.append(mido.MetaMessage("track_name", name=name, time=0))
        build_track(tr, name, evs, cc_lanes.get(name, []), tempo)
        files[name] = mid

    mid = mido.MidiFile(ticks_per_beat=TPQ)
    tr = mido.MidiTrack()
    mid.tracks.append(tr)
    tr.append(mido.MetaMessage("track_name", name="BeatBot - full", time=0))
    tr.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    for ch in (CH_MAIN, CH_QUARTER, CH_BASS, 3, 4, 5, 6):
        _set_bend_range(tr, ch)
    ops = []
    for name, evs in parts.items():
        ch, chq = chan_map[name]
        for p, v, d, t in evs:
            c = CH_DRUM if name in DRUM_PARTS else (chq if (p % 1) != 0 else ch)
            ops.extend(_note_abs_events(c, p, v, d, t))
        for t, kind, v in cc_lanes.get(name, []):
            if kind == "bend":
                ops.append((t, 0, ("pitchwheel", ch, v)))
            else:
                ops.append((t, 0, ("cc", ch, CC_MAP[kind], v)))
    _flush(tr, ops)
    tr.append(mido.MetaMessage("end_of_track", time=TPQ))
    files["FULL_mix"] = mid
    return files

# ---------- maqam hard constraint ----------

def constrain_parts_to_maqam(parts, maqam, root, say=None):
    """HARD RULE (his words): no instrument may ever play outside the project maqam.
    Every pitched event is snapped onto the maqam's quarter-tone grid; drum/percussion
    parts (fixed GM notes, unpitched) pass through. Returns (parts, n_corrected)."""
    from .maqam import snap_to_maqam
    out, fixed = {}, 0
    for name, evs in parts.items():
        if name in DRUM_PARTS:
            out[name] = evs; continue
        nev = []
        for e in evs:
            p, v, d, t = e[0], e[1], e[2], e[3]
            q = snap_to_maqam(p, maqam, root)
            if q != p:
                fixed += 1
            nev.append((q, v, d, t))
        out[name] = nev
    if say and fixed:
        say(f"ظبطت {fixed} نغمة كانت بتطلع بره المقام، دلوقتي كل العزف جواه.")
    return out, fixed

# ---------- full song generator ----------

SONG_STRUCTURES = {
    "classic": [("intro", 4, [1, 4, 1, 5]), ("verse", 8, [1, 1, 4, 5, 1, 1, 4, 1]),
                ("chorus", 8, [4, 4, 1, 1, 5, 4, 1, 1]), ("fill", 2, [5, 1]),
                ("verse", 8, [1, 1, 4, 5, 1, 1, 4, 1]), ("outro", 4, [1, 4, 1, 1])],
    "mahragan": [("intro", 2, [1, 1]), ("verse", 8, [1, 1, 1, 4, 1, 1, 5, 1]),
                 ("chorus", 8, [1, 4, 1, 5, 1, 4, 5, 1]), ("break", 2, [1, 1]),
                 ("chorus", 8, [1, 4, 1, 5, 1, 4, 5, 1]), ("outro", 2, [1, 1])],
    "nasheed": [("intro", 4, [1, 1, 4, 1]), ("verse", 8, [1, 4, 1, 5, 1, 4, 5, 1]),
                ("refrain", 8, [4, 5, 1, 1, 4, 5, 1, 1]), ("verse", 8, [1, 4, 1, 5, 1, 4, 5, 1]),
                ("refrain", 8, [4, 5, 1, 1, 4, 5, 1, 1]), ("outro", 4, [1, 4, 1, 1])],
    "trap": [("intro", 4, [1, 1, 1, 1]), ("hook", 8, [1, 1, 4, 1, 1, 1, 5, 1]),
             ("verse", 16, [1, 1, 1, 1, 4, 4, 1, 1, 1, 1, 1, 1, 5, 4, 1, 1]),
             ("hook", 8, [1, 1, 4, 1, 1, 1, 5, 1]), ("outro", 4, [1, 1, 1, 1])],
    "khaleeji": [("intro", 4, [1, 1, 4, 5]), ("verse", 8, [1, 4, 1, 5, 1, 4, 5, 1]),
                 ("chorus", 8, [4, 1, 4, 5, 4, 1, 5, 1]), ("outro", 4, [1, 5, 1, 1])],
}

STYLE_PRESETS = {
    "egyptian_classic": {"rhythm": "maqsum", "structure": "classic", "bpm": 96,
        "parts": ["lead", "harmony", "strings", "bass", "rhythm", "perc"]},
    "mahragan": {"rhythm": "saidi", "structure": "mahragan", "bpm": 128,
        "parts": ["lead", "bass", "rhythm", "perc"]},
    "khaleeji": {"rhythm": "baladi", "structure": "khaleeji", "bpm": 104,
        "parts": ["lead", "harmony", "strings", "bass", "rhythm"]},
}

PART_INSTRUMENT = {
    "lead": ("Oriental Organ / Mizmar", "أورج شرقي / مزمار"),
    "harmony": ("Accordion / Qanun", "أكورديون / قانون"),
    "strings": ("String Ensemble", "كمان / أوتار"),
    "bass": ("Electric Bass / Organ Pedal", "باص جيتار / بيدال أورج"),
    "rhythm": ("Tabla (doum/tak)", "طبلة (دوم/تك)"),
    "perc": ("Riq / Doff", "رق / دف"),
    "chords": ("Oriental Organ", "أورج شرقي"),
}

# extra percussion: riq (tak=37, duf=47 GM-ish)
PERC_PATTERNS = {
    "maqsum": [(37, 3), (37, 7), (47, 10), (37, 11), (37, 15)],
    "saidi": [(37, 1), (37, 4), (47, 7), (37, 12), (37, 14)],
    "baladi": [(37, 3), (47, 5), (37, 10), (37, 13)],
    "khaleeji": [(37, 0), (47, 3), (37, 6), (47, 8), (37, 11), (47, 14)],     # 3+3+2 feel
    "wahda": [(47, 0), (37, 4), (37, 6), (47, 8), (37, 12)],
    "wahda_slow": [(47, 0), (37, 8), (37, 12)],
    "dabke": [(47, 0), (47, 2), (37, 4), (47, 8), (47, 10), (37, 12), (37, 14)],
}

_PROG_BANK = {
    "intro":   [[1, 1, 4, 1], [1, 5, 4, 1], [1, 1, 2, 5]],
    "verse":   [[1, 1, 4, 5, 1, 1, 4, 1], [1, 2, 4, 5, 1, 6, 4, 1], [1, 4, 2, 5, 1, 4, 5, 1]],
    "chorus":  [[4, 4, 1, 1, 5, 4, 1, 1], [4, 5, 1, 6, 4, 5, 1, 1], [1, 4, 5, 4, 1, 5, 4, 1]],
    "hook":    [[1, 4, 1, 5, 1, 4, 5, 1], [1, 6, 4, 5, 1, 4, 5, 1]],
    "refrain": [[4, 5, 1, 1, 4, 5, 1, 1], [1, 5, 4, 1, 4, 5, 1, 1]],
    "fill":    [[5, 1], [4, 5, 1, 1]],
    "break":   [[1, 1], [4, 1]],
    "outro":   [[1, 4, 1, 1], [4, 5, 1, 1]],
}


def build_dynamic_structure(struct_key, target_seconds, bpm, vocal_sections=None):
    """Build a section list [(sec_name, sec_bars, prog), ...] that matches the vocal's
    actual duration and section structure with real harmonic variation (no 8-bar loop filler)."""
    bar_sec = 4.0 * 60.0 / max(40.0, float(bpm))
    total_bars = max(8, int(round(float(target_seconds) / bar_sec)))
    if vocal_sections:
        raw_bars = [max(2, int(s.get("bars", 4))) for s in vocal_sections]
        s_sum = sum(raw_bars) or 1
        # Rescale bars to match exact total_bars
        scaled = [max(2, int(round(b * total_bars / s_sum))) for b in raw_bars]
        diff = total_bars - sum(scaled)
        if scaled:
            scaled[-1] = max(2, scaled[-1] + diff)
        out, seen = [], {}
        for s, nb in zip(vocal_sections, scaled):
            k = s.get("kind", "verse")
            if k not in _PROG_BANK:
                k = "verse"
            idx = seen.get(k, 0)
            seen[k] = idx + 1
            progs = _PROG_BANK[k]
            out.append((k, nb, progs[idx % len(progs)]))
        return out

    # No explicit vocal sections: build a varied multi-section arc up to total_bars
    base = list(SONG_STRUCTURES.get(struct_key, SONG_STRUCTURES["classic"]))
    out = []
    remaining = total_bars
    seen = {}
    intro = base[0]
    intro_b = min(intro[1], max(2, total_bars // 8))
    out.append(("intro", intro_b, _PROG_BANK["intro"][0]))
    remaining -= intro_b
    outro_b = min(base[-1][1], max(2, remaining // 6)) if remaining > 6 else max(2, remaining)
    body_rem = max(0, remaining - outro_b)
    cycle = ["verse", "chorus", "verse", "chorus", "break", "chorus"]
    ci = 0
    while body_rem > 0:
        kind = cycle[ci % len(cycle)]
        ci += 1
        want = 2 if kind in ("break", "fill") else 8
        nb = min(want, body_rem)
        if nb < 2 and out:
            n0, b0, p0 = out[-1]
            out[-1] = (n0, b0 + nb, p0)
            body_rem = 0
            break
        idx = seen.get(kind, 0)
        seen[kind] = idx + 1
        progs = _PROG_BANK[kind]
        out.append((kind, nb, progs[idx % len(progs)]))
        body_rem -= nb
    if outro_b > 0:
        out.append(("outro", outro_b, _PROG_BANK["outro"][seen.get("outro", 0) % len(_PROG_BANK["outro"])]))
    return out


def full_song(maqam_name, root, style="egyptian_classic", octave=4, seed=42,
              bpm_override=None, target_seconds=None, vocal_sections=None):
    """Full song: structure (intro/verse/chorus/fill/outro) with all instrument
    parts as separate event lists. Returns (parts {name: events}, bpm, structure)."""
    from .maqam import maqam_scale, maqam_chords, RHYTHMS, DRUMS
    import random as _r
    preset = STYLE_PRESETS[style]
    bpm = int(round(bpm_override)) if (bpm_override and bpm_override > 0) else preset["bpm"]
    rng = _r.Random(seed)
    scale = maqam_scale(maqam_name, root, octave)
    chords = maqam_chords(maqam_name, root, octave)
    bar_ticks = TPQ * 4
    step16 = bar_ticks // 16
    parts = {p: [] for p in preset["parts"]}
    lead_deg = 0
    bar_i = 0
    if target_seconds is not None or vocal_sections is not None:
        sec_list = build_dynamic_structure(preset["structure"], target_seconds or 60.0, bpm, vocal_sections)
        struct_out = sec_list
    else:
        sec_list = SONG_STRUCTURES[preset["structure"]]
        struct_out = preset["structure"]
    for sec_idx, (sec_name, sec_bars, prog) in enumerate(sec_list):
        density = {"intro": 0.58, "verse": 0.82, "chorus": 1.0, "hook": 1.0, "refrain": 0.95, "fill": 0.5, "break": 0.4, "outro": 0.58}.get(sec_name, 0.82)
        reg_shift = 12 if (sec_name in ("chorus", "hook") and sec_idx >= 3) else 0
        for b in range(sec_bars):
            deg = prog[b % len(prog)]
            chord = chords[(deg - 1) % 7]
            vel = phrase_velocity(bar_i, int(82 * density))
            bt = bar_i * bar_ticks
            if "harmony" in parts or "chords" in parts:
                tgt = "harmony" if "harmony" in parts else "chords"
                for j, p in enumerate(chord["pitches"]):
                    parts[tgt].append((p, vel - 6, bar_ticks - 30, bt + j * 14))
                if sec_name != "intro" or b % 2 == 0:
                    parts[tgt].append((chord["pitches"][0] - 12, vel - 14, bar_ticks - 30, bt + 6))
            if "strings" in parts and sec_name not in ("intro", "break"):
                oct_up = 12 if sec_name in ("chorus", "hook", "refrain") else 0
                for p in chord["pitches"]:
                    parts["strings"].append((p + 12 + oct_up, vel - 20, bar_ticks - 20, bt + 8))
            if "bass" in parts and sec_name != "break":
                r = scale[(deg - 1) % 7] - 24
                parts["bass"].append((r, 92, bar_ticks - 60, bt))
                if b % 2 == 1 or sec_name in ("chorus", "hook"):
                    parts["bass"].append((chord["pitches"][2] - 24, 78, step16 * 2, bt + bar_ticks - step16 * 2))
            if "rhythm" in parts:
                if sec_name == "break" and b < sec_bars - 1:
                    parts["rhythm"].append((DRUMS["doum"], int(90 * density), step16 * 2, bt))
                else:
                    for drum, st in RHYTHMS[preset["rhythm"]]:
                        acc = 112 if st in (0, 8) else 84
                        parts["rhythm"].append((DRUMS[drum], int(acc * density), step16, bt + st * step16))
                    # Section boundary fill on last bar of section
                    if b == sec_bars - 1 and sec_name not in ("outro",):
                        for fill_st in (12, 13, 14, 15):
                            parts["rhythm"].append((DRUMS["tak"], int(95 * density), step16 // 2, bt + fill_st * step16))
            if "perc" in parts and sec_name not in ("intro", "break"):
                for note, st in PERC_PATTERNS.get(preset["rhythm"], []):
                    parts["perc"].append((note, int(80 * density), step16, bt + st * step16))
            if "lead" in parts and sec_name != "break":
                evs, lead_deg = _lead_line(scale, bt, bar_ticks, bar_i, rng,
                                           start_deg=lead_deg, register_shift=reg_shift,
                                           sec_name=sec_name, sec_idx=sec_idx)
                parts["lead"] += evs
            bar_i += 1
    out = {}
    for name, evs in parts.items():
        out[name] = humanize(evs, seed + zlib.crc32(name.encode("utf-8")) % 100, timing_std=7, vel_std=7)
    return out, bpm, struct_out

# ---------- broad style library integration ----------
def _western_rhythms():
    # GM-ish: kick=doum(36), snare=tak(38), hat=ka(37), 16 steps
    K, S, H = "doum", "tak", "ka"
    return {
        "pop_4":  [(K,0),(H,2),(S,4),(H,6),(K,8),(H,10),(S,12),(H,14)],
        "rock_8": [(K,0),(K,2),(S,4),(K,6),(K,8),(S,12)] + [(H,i) for i in range(0,16,2)],
        "ballad_6": [(K,0),(S,6),(K,9),(H,12)],
        "swing":  [(K,0),(H,0),(H,3),(S,4),(H,6),(K,8),(H,8),(H,11),(S,12),(H,14)],
        "shuffle":[(K,0),(H,0),(H,3),(S,4),(H,6),(K,8),(H,8),(S,12),(H,14)],
        "rnb":    [(K,0),(H,2),(K,3),(S,4),(H,6),(K,10),(S,12),(H,14)],
        "latin":  [(K,0),(H,2),(S,3),(H,4),(S,6),(K,8),(H,10),(S,11),(H,14)],
        "reggae": [(H,0),(K,4),(S,4),(H,4),(H,6),(H,8),(K,12),(S,12),(H,12),(H,14)],
        "orchestral": [(K,0),(S,8)],
        "edm_4":  [(K,0),(K,4),(K,8),(K,12),(S,4),(S,12),(H,2),(H,6),(H,10),(H,14)],
        "house_4":[(K,0),(K,4),(K,8),(K,12),(H,2),(H,6),(H,10),(H,14),(S,4),(S,12)],
        "techno_4":[(K,0),(K,4),(K,8),(K,12),(H,0),(H,2),(H,4),(H,6),(H,8),(H,10),(H,12),(H,14)],
        "trap":   [(K,0),(S,8),(K,10),(H,0),(H,1),(H,2),(H,4),(H,6),(H,7),(H,8),(H,10),(H,12),(H,14)],
        "boom_bap":[(K,0),(K,3),(S,4),(H,6),(K,8),(S,12),(H,14)] + [(H,i) for i in range(0,16,4)],
        "lofi":   [(K,0),(S,4),(K,7),(H,8),(S,12),(H,14)],
        "drill":  [(K,0),(K,6),(S,8),(K,11),(H,0),(H,2),(H,4),(H,6),(H,8),(H,10),(H,12),(H,14)],
        "afro":   [(K,0),(K,3),(K,6),(K,10),(S,4),(S,12),(H,2),(H,6),(H,8),(H,14)],
        "dembow": [(K,0),(S,3),(S,6),(K,8),(S,11),(S,14)],
        "khaleeji": [(K,0),(K,2),(S,4),(K,6),(S,10),(K,12),(S,14)],
        "funk_16": [(K,0),(H,0),(H,2),(S,4),(H,4),(K,6),(H,6),(H,8),(K,10),(S,12),(H,12),(H,14),(K,15)],
    }

PART_MAP = {  # any style part name -> core engine part
    "lead": "lead", "melody": "lead",
    "harmony": "harmony", "chords": "harmony", "stab": "harmony", "keys": "harmony",
    "piano": "harmony", "comping": "harmony", "pads": "harmony", "gtr": "harmony",
    "skank": "harmony", "piano_montuno": "harmony", "rhythm_gtr": "harmony", "arp": "harmony",
    "strings": "strings", "brass": "strings", "woodwinds": "strings", "choir": "strings",
    "bass": "bass", "bass_808": "bass", "walking_bass": "bass",
    "rhythm": "rhythm", "drums": "rhythm", "drums_brush": "rhythm", "hihat_rolls": "rhythm",
    "perc": "perc", "perc_riq": "perc", "perc_drum": "perc", "perc_kit": "perc",
    "perc_congas": "perc", "perc_accordion": "perc", "perc_taiko": "perc", "timpani": "perc", "fx": "perc",
}

def style_preset(style_id):
    """Build an engine preset from the broad style library (styles.py)."""
    from .styles import STYLE_MAP
    from .maqam import RHYTHMS
    RHYTHMS.update(_western_rhythms())
    st = STYLE_MAP[style_id]
    parts = []
    for p in st.parts:
        cp = PART_MAP.get(p)
        if cp and cp not in parts:
            parts.append(cp)
    if "lead" not in parts: parts.insert(0, "lead")
    if "rhythm" not in parts: parts.append("rhythm")
    structure = st.structure if st.structure in SONG_STRUCTURES else "classic"
    rhythm = st.rhythm if st.rhythm in RHYTHMS else "pop_4"
    return {"rhythm": rhythm, "structure": structure,
            "bpm": int(sum(st.bpm) / 2), "parts": parts}

def full_song_any(maqam_name, root, style_id, octave=4, seed=42,
                  bpm_override=None, target_seconds=None, vocal_sections=None):
    """full_song with any style from the broad library."""
    STYLE_PRESETS[style_id] = style_preset(style_id)
    parts, bpm, structure = full_song(
        maqam_name, root, style=style_id, octave=octave, seed=seed,
        bpm_override=bpm_override, target_seconds=target_seconds, vocal_sections=vocal_sections,
    )
    from . import style_voices as SV
    voices, prov = SV.select_voices(style_id)
    full_song_any.last_provenance = prov          # who decided these extra parts (author_assumption unless a verified rule overrides)
    if voices:
        extra = SV.build(style_id, voices, SONG_STRUCTURES, structure, maqam_name, root, octave, seed)
        for k, evs in extra.items():
            # crc32, not hash(): str hashing is per-process randomized (PYTHONHASHSEED),
            # which made the same song humanize differently on every CI run
            parts[k] = humanize(evs, seed + zlib.crc32(k.encode("utf-8")) % 100, timing_std=5, vel_std=6)
    parts, _ = constrain_parts_to_maqam(parts, maqam_name, root)   # hard gate: nothing leaves outside the maqam
    return parts, bpm, structure
