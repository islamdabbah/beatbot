"""DAW-agnostic pattern export (Islam, Dec 2): the arrangement comes out as
ready-made patterns - one MIDI file per song section ("باترن ١", "باترن ٢"...) -
that he drops into ANY DAW (FL Studio patterns, ACID, ...). Not tied to one host:
standard type-1 MIDI, one track per part, time re-zeroed at the section start.
Audio stems stay the optional parallel output of host_render; this module is MIDI only.
"""
import os
import mido
from .midi_engine import (TPQ, CH_MAIN, CH_QUARTER, CH_BASS, CH_DRUM,
                          _note_abs_events, _flush, _set_bend_range)

DRUM_PARTS = {"rhythm", "perc", "hihat", "daff", "perc_kit", "perc_riq", "perc_drum"}
CHAN = {"bass": (CH_BASS, CH_BASS), "bass_808": (CH_BASS, CH_BASS)}
DEFAULT_CH = (CH_MAIN, CH_QUARTER)

# Playlist-style track naming (his FL reference): drums split into named instrument
# tracks, melodic parts use clear names. GM-ish map; doum=Kick, tak=Snare.
DRUM_NOTE_NAMES = {35: "Kick", 36: "Kick", 38: "Snare", 40: "Snare", 39: "Clap",
                   42: "Hihat", 44: "Hihat", 46: "Open Hat", 37: "Rim"}

from .layout import LABEL as PART_LABEL

def _drum_name(note):
    return DRUM_NOTE_NAMES.get(int(note), f"Perc {int(note)}")

def _group_drum_events(evs):
    """Split a drum part's events into {instrument_name: events} by note number."""
    groups = {}
    for p, v, d, t in evs:
        groups.setdefault(_drum_name(p), []).append((p, v, d, t))
    return groups

AR_NUM = "٠١٢٣٤٥٦٧٨٩"

def _ar_num(n):
    return "".join(AR_NUM[int(d)] for d in str(n))

def sections_of(structure):
    """[(sec_name, start_tick, end_tick)] from [(sec_name, sec_bars, prog)...].
    Accepts a SONG_STRUCTURES key too (what full_song/full_song_any return)."""
    if isinstance(structure, str):
        from .midi_engine import SONG_STRUCTURES
        structure = SONG_STRUCTURES[structure]
    out, t = [], 0
    bar = TPQ * 4
    for sec_name, sec_bars, _prog in structure:
        out.append((sec_name, t, t + sec_bars * bar))
        t += sec_bars * bar
    return out

def export_patterns(parts, structure, bpm, outdir, prefix="Pattern"):
    """Slice the full-song parts into one type-1 MIDI per section.
    Returns [{"file": path, "label": "باترن ١ (intro)", "section": sec_name,
              "bars": sec_bars, "parts": [names with notes]}].
    Sections or parts with no notes are skipped (nothing faked)."""
    tempo = mido.bpm2tempo(bpm)
    secs = sections_of(structure)
    # never drop a note silently: if any event lands past the last section's end
    # (generation spillover), extend the last section to cover it
    last_t = max((t for evs in parts.values() for (_p, _v, _d, t) in evs), default=0)
    if secs and last_t >= secs[-1][2]:
        n, t0, _t1 = secs[-1]
        secs[-1] = (n, t0, last_t + 1)
    results = []
    for idx, (sec_name, t0, t1) in enumerate(secs, 1):
        mid = mido.MidiFile(ticks_per_beat=TPQ)
        tr0 = mido.MidiTrack()
        mid.tracks.append(tr0)
        tr0.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
        used = []
        for name, evs in parts.items():
            seg = [(p, v, d, t - t0) for (p, v, d, t) in evs if t0 <= t < t1]
            if not seg:
                continue
            if name in DRUM_PARTS:
                # split into named instrument tracks (Kick, Snare, Hihat...) like his FL playlist
                for tr_name, g_evs in sorted(_group_drum_events(seg).items()):
                    tr = mido.MidiTrack()
                    mid.tracks.append(tr)
                    tr.append(mido.MetaMessage("track_name", name=tr_name, time=0))
                    ops = []
                    for p, v, d, t in g_evs:
                        ops.extend(_note_abs_events(CH_DRUM, p, v, d, t))
                    _flush(tr, ops)
                    tr.append(mido.MetaMessage("end_of_track", time=TPQ))
                used.append(name)
                continue
            tr = mido.MidiTrack()
            mid.tracks.append(tr)
            tr.append(mido.MetaMessage("track_name", name=PART_LABEL.get(name, name.replace('_', ' ').title()), time=0))
            ch, chq = CHAN.get(name, DEFAULT_CH)
            _set_bend_range(tr, ch)
            _set_bend_range(tr, chq)
            ops = []
            for p, v, d, t in seg:
                c = chq if (p % 1) != 0 else ch
                ops.extend(_note_abs_events(c, p, v, d, t))
            _flush(tr, ops)
            tr.append(mido.MetaMessage("end_of_track", time=TPQ))
            used.append(name)
        if not used:
            continue
        path = os.path.join(outdir, f"{prefix}_{idx:02d}_{sec_name}.mid")
        mid.save(path)
        bars = (t1 - t0) // (TPQ * 4)
        results.append({"file": path, "label": f"باترن {_ar_num(idx)} ({sec_name})",
                        "section": sec_name, "bars": bars, "parts": used})
    return results
