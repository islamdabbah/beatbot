"""Project layout convention (Islam: 'ما تركبش تحت بعض'): every element on its OWN
track, fixed order, numbered names, nothing stacked.
Order TOP to BOTTOM: music tracks numbered 01.. (drums/percussion first, then bass,
harmony/chords, strings, lead last of the music), then vocals at the BOTTOM.
The order within the music block is OUR ASSUMPTION (he only specified 'vocals below,
music numbered above'); it is one list below so it is easy to change."""
MUSIC_ORDER = ["rhythm", "perc", "hihat", "daff", "perc_kit", "perc_riq", "perc_drum", "bass", "bass_808",
               "chords", "harmony", "stab", "qanun", "accordion", "pad", "strings", "lead"]
LABEL = {"rhythm": "Rhythm", "perc": "Percussion", "perc_kit": "Drum Kit", "perc_riq": "Riq",
         "perc_drum": "Drums", "bass": "Bass", "bass_808": "808 Bass", "chords": "Chords",
         "harmony": "Harmony", "strings": "Strings", "lead": "Lead"}

def order_tracks(part_names, vocals=()):
    """-> [{"order": 1.., "name": "01 Bass", "part": "bass", "kind": "music"}, ... vocals last].
    Unknown parts go after known music parts (alphabetical), before vocals. One track per part."""
    known = [p for p in MUSIC_ORDER if p in part_names]
    extra = sorted(p for p in part_names if p not in MUSIC_ORDER)
    out = []
    for i, p in enumerate(known + extra, 1):
        out.append({"order": i, "name": f"{i:02d} {LABEL.get(p, p.replace('_', ' ').title())}", "part": p, "kind": "music"})
    for j, v in enumerate(vocals, 1):
        out.append({"order": len(out) + 1, "name": f"Vocal {j}" if len(vocals) > 1 else "Vocal", "part": v, "kind": "vocal"})
    return out
