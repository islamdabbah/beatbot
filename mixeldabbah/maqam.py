"""Maqam definitions with quarter-tone support.
Intervals are in semitones from the root; 0.5 = quarter tone (50 cents).
Standard maqamworld.com interval spellings.
"""

# Jins (trichord/tetrachord) spellings for reference
AJNAS = {
    "kurd":     [1, 2, 1],
    "hijaz":    [1, 3, 1],
    "nahawand": [2, 1, 2],
    "rast":     [2, 1.5, 1.5],
    "bayati":   [1.5, 1.5, 2],
    "ajam":     [2, 2, 1],
    "saba":     [1.5, 1.5, 1],
    "sikah":    [1.5, 2, 1.5],
}

# Full maqam scales: semitone positions from root (7 degrees + octave)
MAQAMAT = {
    # --- Eastern maqamat by family (intervals in semitones, 0.5 = quarter tone) ---
    # Rast family
    "rast":            [0, 2, 3.5, 5, 7, 9, 10.5],
    "mahur":           [0, 2, 3.5, 5, 7, 9, 11],
    "nairuz":          [0, 2, 3.5, 5, 7, 8, 10.5],
    "suznak":          [0, 2, 3.5, 5, 7, 8, 10.5],
    "yakah":           [0, 2, 3.5, 5, 7, 9, 10.5],
    "dalanshin":       [0, 1.5, 3.5, 5, 7, 9, 10.5],
    # Bayati family
    "bayati":          [0, 1.5, 3, 5, 7, 8, 10],
    "bayati_shuri":    [0, 1.5, 3, 5, 7, 8, 10],
    "hussaini":        [0, 1.5, 3, 5, 7, 9, 10],
    "nahfat":          [0, 1.5, 3, 5, 7, 8, 10],
    "ushaq_masri":     [0, 1.5, 3, 5, 7, 8, 10],
    # Hijaz family
    "hijaz":           [0, 1, 4, 5, 7, 8, 10],
    "hijazkar":        [0, 1, 4, 5, 7, 8, 11],
    "shadd_araban":    [0, 1, 4, 5, 7, 8.5, 10.5],
    "shahnaz":         [0, 1, 4, 5, 7, 8, 11],
    "suzidil":         [0, 1, 4, 5, 7, 9, 10],
    "zanjaran":        [0, 1, 4, 5, 7, 8, 11],
    # Kurd family
    "kurd":            [0, 1, 3, 5, 7, 8, 10],
    "hijazkar_kurd":   [0, 1, 4, 5, 7, 8, 10],
    # Nahawand family
    "nahawand":        [0, 2, 3, 5, 7, 8, 11],
    "nahawand_murassa":[0, 2, 3, 5, 7, 9, 11],
    # Nikriz family
    "nikriz":          [0, 2, 3, 6, 7, 8, 11],
    "nawa_athar":      [0, 2, 3, 6, 7, 8, 11],
    "athar_kurd":      [0, 1, 3, 6, 7, 8, 11],
    # Sikah family
    "sikah":           [0, 1.5, 3.5, 5, 7, 8.5, 10.5],
    "huzam":           [0, 1.5, 3.5, 5, 7, 8, 10],
    "iraq":            [0, 1.5, 3.5, 5, 7, 8.5, 10],
    "bastanikar":      [0, 1.5, 3.5, 5, 7, 9, 10.5],
    "mustaar":         [0, 2.5, 3.5, 5, 7, 8.5, 10.5],
    "rahat_al_arwah":  [0, 1.5, 3.5, 5, 7, 8.5, 10],
    # Saba family
    "saba":            [0, 1.5, 3, 4, 7, 8, 10],
    "saba_zamzam":     [0, 1.5, 3, 4, 7, 8, 10],
    # Ajam family
    "ajam":            [0, 2, 4, 5, 7, 9, 11],
    "jiharkah":        [0, 2, 4, 5, 7, 9, 11],
    "shawq_afza":      [0, 2, 4, 5, 7, 8, 11],
    # --- Western modes & scales ---
    "ionian":          [0, 2, 4, 5, 7, 9, 11],
    "dorian":          [0, 2, 3, 5, 7, 9, 10],
    "phrygian":        [0, 1, 3, 5, 7, 8, 10],
    "lydian":          [0, 2, 4, 6, 7, 9, 11],
    "mixolydian":      [0, 2, 4, 5, 7, 9, 10],
    "aeolian":         [0, 2, 3, 5, 7, 8, 10],
    "locrian":         [0, 1, 3, 5, 6, 8, 10],
    "harmonic_minor":  [0, 2, 3, 5, 7, 8, 11],
    "melodic_minor":   [0, 2, 3, 5, 7, 9, 11],
    "harmonic_major":  [0, 2, 4, 5, 7, 8, 11],
    "double_harmonic": [0, 1, 4, 5, 7, 8, 11],
    "phrygian_dominant":[0, 1, 4, 5, 7, 8, 10],
    "major_pentatonic":[0, 2, 4, 7, 9],
    "minor_pentatonic":[0, 3, 5, 7, 10],
    "blues":           [0, 3, 5, 6, 7, 10],
    "whole_tone":      [0, 2, 4, 6, 8, 10],
}

FAMILIES = {
    "راست Rast": ["rast", "mahur", "nairuz", "suznak", "yakah", "dalanshin"],
    "بياتي Bayati": ["bayati", "bayati_shuri", "hussaini", "nahfat", "ushaq_masri"],
    "حجاز Hijaz": ["hijaz", "hijazkar", "shadd_araban", "shahnaz", "suzidil", "zanjaran"],
    "كرد Kurd": ["kurd", "hijazkar_kurd"],
    "نهاوند Nahawand": ["nahawand", "nahawand_murassa"],
    "نكريز Nikriz": ["nikriz", "nawa_athar", "athar_kurd"],
    "سيكا Sikah": ["sikah", "huzam", "iraq", "bastanikar", "mustaar", "rahat_al_arwah"],
    "صبا Saba": ["saba", "saba_zamzam"],
    "عجم Ajam": ["ajam", "jiharkah", "shawq_afza"],
    "غربي Western": ["ionian", "dorian", "phrygian", "lydian", "mixolydian", "aeolian",
                     "locrian", "harmonic_minor", "melodic_minor", "harmonic_major",
                     "double_harmonic", "phrygian_dominant", "major_pentatonic",
                     "minor_pentatonic", "blues", "whole_tone"],
}

WESTERN_SCALES = set(FAMILIES["غربي Western"])
ARABIC_MAQAMAT = {k: v for k, v in MAQAMAT.items() if k not in WESTERN_SCALES}


def is_arabic_maqam(name):
    """True when `name` is an Arabic/Eastern maqam rather than a Western-only mode."""
    return bool(name) and name.lower() in ARABIC_MAQAMAT

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
AR_NOTE = {"C": "دو", "D": "ري", "E": "مي", "F": "فا", "G": "صول", "A": "لا", "B": "سي"}

def name_to_midi(name, octave=4):
    name = name.strip()
    pc = NOTE_NAMES.index(name)
    return 12 * (octave + 1) + pc

def maqam_scale(maqam, root="C", octave=4):
    """Return scale degrees as absolute pitches in semitones (floats; .5 = quarter sharp)."""
    root_midi = name_to_midi(root, octave)
    return [root_midi + iv for iv in MAQAMAT[maqam.lower()]]

def scale_note_names(maqam, root="C"):
    """Arabic+Western names for each degree, with flat/sharp/quarter spelling."""
    scale = maqam_scale(maqam, root, 4)
    names = []
    for p in scale:
        base = int(p) % 12
        quarter = (p - int(p)) == 0.5
        if quarter:
            # spell as the lower note + half-sharp
            nm = NOTE_NAMES[base]
            names.append((nm + "+", AR_NOTE.get(nm, nm) + "+"))
        else:
            nm = NOTE_NAMES[base]
            names.append((nm, AR_NOTE.get(nm, nm)))
    return names

def maqam_chords(maqam, root="C", octave=4):
    """Build a triad on each scale degree (1-3-5 stacking within the scale)."""
    scale = maqam_scale(maqam, root, octave)
    chords = []
    n = len(scale)
    for i in range(n):
        triad = [scale[i], scale[(i + 2) % n] + (12 if (i + 2) >= n else 0),
                 scale[(i + 4) % n] + (12 if (i + 4) >= n else 0)]
        third = triad[1] - triad[0]
        fifth = triad[2] - triad[0]
        if third == 4 and fifth == 7: q = "major"
        elif third == 3 and fifth == 7: q = "minor"
        elif third == 3 and fifth == 6: q = "diminished"
        elif third == 4 and fifth == 8: q = "augmented"
        else: q = "quarter-tone"  # contains quarter-tone member
        chords.append({"degree": i + 1, "pitches": triad, "quality": q})
    return chords

def scale_pcs24(maqam, root="C"):
    """Allowed pitch classes on the quarter-tone grid (0..23) for maqam on root."""
    r = NOTE_NAMES.index(root) if isinstance(root, str) else int(root)
    return {int(round(2 * (r + iv))) % 24 for iv in MAQAMAT[maqam.lower()]}

def snap_to_maqam(pitch, maqam, root="C"):
    """Hard rule helper: nearest pitch on the quarter-tone grid whose pitch class
    belongs to the maqam. Ties resolve downward (melodic gravity to the lower degree)."""
    pcs = scale_pcs24(maqam, root)
    q = int(round(pitch * 2))
    if q % 24 in pcs:
        return q / 2.0
    for d in range(1, 25):
        if (q - d) % 24 in pcs:
            return (q - d) / 2.0
    return q / 2.0  # unreachable: every maqam has >= 5 degrees

def has_quarter_tones(maqam):
    return any((iv % 1) != 0 for iv in MAQAMAT[maqam.lower()])

def list_maqamat():
    return sorted(MAQAMAT.keys())

# Egyptian rhythm patterns (16 steps per bar, values: hit strength or None)
# GM-ish drum map: doum=36, tak=38, ka=37, rim=40, etc.
DRUMS = {"doum": 36, "tak": 38, "ka": 37}
RHYTHMS = {
    # D T . T D . T . . T . T D . T .
    "maqsum": [("doum",0),("tak",2),("tak",4),("doum",6),("tak",8),("doum",10),("tak",12),("tak",14)],
    # D D . . T D . . T . . . D . T .  (saidi)
    "saidi":  [("doum",0),("doum",2),("tak",6),("doum",8),("tak",10)],
    # D D . T . D . T . . T . D . . .  (baladi)
    "baladi": [("doum",0),("doum",2),("tak",4),("doum",6),("tak",8),("tak",12),("doum",14)],
    # D . . . T . . . D . . . T . . .  (wahda)
    "wahda":  [("doum",0),("tak",4),("doum",8),("tak",12)],
    # D . T D . T . .  (dabke — شامي)
    "dabke":  [("doum",0),("tak",4),("doum",6),("tak",8),("doum",12),("tak",14)],
    # D T . . D . T .  (wahda slow)
    "wahda_slow": [("doum",0),("tak",2),("doum",8),("tak",10)],
}
