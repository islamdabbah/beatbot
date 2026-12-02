"""Style library: broad genre/style catalog for the full-song generator.
Each style = structure template + rhythm/groove recipe + suggested instrument parts.
TESTED: every style generates a complete multi-track MIDI song without error.
"""
from dataclasses import dataclass, field

@dataclass
class Style:
    id: str
    name_ar: str
    name_en: str
    family: str           # oriental / western / electronic / fusion
    structure: str        # song-structure template key used by generator
    rhythm: str           # rhythm preset key
    bpm: tuple            # typical range
    parts: tuple          # suggested part names (MIDI tracks)

STYLE_LIST = [
    # --- Egyptian / Arabic ---
    Style("classic_tarab", "طرب كلاسيكي", "Classic Tarab", "oriental", "classic", "maqsum", (60, 100), ("lead","harmony","strings","bass","perc_riq","perc_drum")),
    Style("mahragan", "مهرجانات", "Mahragan / Electro Shaabi", "oriental", "mahragan", "saidi", (128, 140), ("lead","harmony","bass_808","perc_kit","fx")),
    Style("shaabi_pop", "شعبي مودرن", "Modern Shaabi Pop", "oriental", "mahragan", "maqsum", (110, 130), ("lead","harmony","bass","perc_kit")),
    Style("saidi", "صعيدي", "Saidi", "oriental", "classic", "saidi", (100, 130), ("lead","harmony","strings","bass","perc")),
    Style("baladi", "بلدي", "Baladi", "oriental", "classic", "baladi", (70, 100), ("lead","harmony","bass","perc_riq","perc_accordion")),
    Style("khaleeji", "خليجي", "Khaleeji", "oriental", "khaleeji", "khaleeji", (90, 120), ("lead","harmony","strings","bass","perc")),
    Style("turkish_pop", "تركي", "Turkish Pop", "oriental", "classic", "maqsum", (100, 128), ("lead","harmony","strings","bass","perc_kit")),
    Style("nasheed", "أناشيد", "Nasheed (vocal-led)", "oriental", "nasheed", "wahda_slow", (70, 110), ("lead","harmony","bass","perc")),
    Style("iraqi", "عراقي", "Iraqi", "oriental", "classic", "wahda", (70, 110), ("lead","harmony","bass","perc")),
    # --- Western ---
    Style("pop", "بوب", "Pop", "western", "classic", "pop_4", (90, 130), ("lead","harmony","pads","bass","drums")),
    Style("rock", "روك", "Rock", "western", "classic", "rock_8", (110, 160), ("lead","rhythm_gtr","bass","drums")),
    Style("ballad", "بالاد", "Ballad", "western", "classic", "ballad_6", (60, 80), ("lead","piano","strings","bass","drums_brush")),
    Style("jazz", "جاز", "Jazz", "western", "classic", "swing", (100, 200), ("lead","comping","walking_bass","drums_brush")),
    Style("blues", "بلوز", "Blues", "western", "classic", "shuffle", (70, 120), ("lead","comping","bass","drums")),
    Style("funk", "فانك", "Funk", "western", "classic", "funk_16", (90, 115), ("lead","rhythm_gtr","bass_slap","drums","horns")),
    Style("soul_rnb", "سول وأر آند بي", "Soul / RnB", "western", "classic", "rnb", (65, 100), ("lead","keys","bass","drums")),
    Style("latin", "لاتيني", "Latin", "western", "classic", "latin", (90, 130), ("lead","piano_montuno","bass","perc_congas","drums")),
    Style("reggae", "ريجي", "Reggae", "western", "classic", "reggae", (70, 90), ("lead","skank","bass","drums")),
    Style("classical", "كلاسيكي", "Classical / Orchestral", "western", "classic", "orchestral", (60, 140), ("melody","strings","brass","woodwinds","bass","timpani")),
    Style("cinematic", "سينمائي", "Cinematic / Film Score", "western", "classic", "orchestral", (60, 120), ("melody","strings","brass","choir","perc_taiko")),
    # --- Electronic / Urban ---
    Style("edm", "موسيقى إلكترونية", "EDM / Festival", "electronic", "classic", "edm_4", (124, 132), ("lead","chords","bass","drums","fx")),
    Style("house", "هاوس", "House", "electronic", "classic", "house_4", (120, 128), ("lead","stab","bass","drums")),
    Style("techno", "تكنو", "Techno", "electronic", "classic", "techno_4", (125, 140), ("lead","arp","bass","drums")),
    Style("trap", "تراب", "Trap", "electronic", "trap", "trap", (130, 170), ("lead","chords","bass_808","hihat_rolls","drums")),
    Style("hiphop", "هيب هوب / راب", "Hip-Hop / Rap", "electronic", "classic", "boom_bap", (85, 105), ("lead","keys","bass","drums")),
    Style("lofi", "لوفاي", "Lo-Fi", "electronic", "classic", "lofi", (70, 90), ("lead","keys","bass","drums")),
    Style("drill", "دريل", "Drill", "electronic", "trap", "drill", (140, 150), ("lead","chords","bass_808","drums")),
    Style("afrobeat", "أفروبيت", "Afrobeat", "electronic", "classic", "afro", (95, 115), ("lead","gtr","bass","perc","drums")),
    Style("reggaeton", "ريجيتون", "Reggaeton", "electronic", "classic", "dembow", (85, 100), ("lead","chords","bass","drums")),
    Style("gospel", "جوسبل", "Gospel", "western", "classic", "ballad_6", (65, 95), ("lead","piano","choir","bass","drums")),
    Style("oriental_dance", "رقص شرقي", "Oriental Dance", "oriental", "mahragan", "baladi", (100, 125), ("lead","harmony","bass","perc")),
    # --- Channel references (قنوات إسلام المرجعية — أنماط مدروسة من العناوين المنشورة) ---
    Style("wagdy_pop", "أحمد وجدي بوب", "Ahmed Wagdy Pop", "oriental", "classic", "maqsum", (85, 115), ("lead","harmony","strings","piano","bass","perc_kit","gtr")),
    Style("tamer_ballad", "تامر عاشور (رومانسي)", "Tamer Ashour Ballad", "oriental", "classic", "wahda", (65, 95), ("lead","strings","piano","bass","perc")),
    Style("sasa_mahragan", "عصام صاصا (مهرجان)", "Essam Sasa Mahragan", "oriental", "mahragan", "saidi", (128, 145), ("lead","harmony","bass_808","perc_kit","fx")),
    Style("karem_maqsum", "كارم مطر (مقسوم)", "Karem Matar Maqsum", "oriental", "classic", "maqsum", (95, 125), ("lead","harmony","strings","bass","perc_drum","perc_riq")),
    Style("negm_layered", "نجم (لايرنج)", "Negm Layered Pop", "fusion", "classic", "pop_4", (95, 125), ("lead","chords","pads","bass","rhythm","fx")),
    Style("elabd_shaabi", "العبد برودكشن (شعبي)", "El Abd Shaabi Pop", "oriental", "mahragan", "maqsum", (100, 130), ("lead","harmony","strings","bass","perc_drum","perc_kit")),
    Style("hosny_pop", "تامر حسني (بوب)", "Tamer Hosny Pop", "oriental", "classic", "maqsum", (90, 125), ("lead","harmony","strings","piano","bass","perc_kit")),
    # --- لهجات وألوان عربية أوسع (per-dialect library) ---
    Style("levant_dabke", "شامي دبكة", "Levantine Dabke", "oriental", "classic", "dabke", (110, 140), ("lead","harmony","bass","perc_drum","perc_kit")),
    Style("levant_pop", "شامي بوب", "Levantine Pop", "oriental", "classic", "maqsum", (90, 120), ("lead","harmony","strings","bass","perc_kit")),
    Style("iraqi_slow", "عراقي هادئ", "Iraqi Slow", "oriental", "classic", "wahda_slow", (60, 90), ("lead","harmony","strings","bass","perc")),
    Style("moroccan_rai", "مغربي راي", "Moroccan Rai", "oriental", "classic", "maqsum", (95, 125), ("lead","harmony","bass","perc","perc_congas")),
    Style("sudanese", "سوداني", "Sudanese", "oriental", "classic", "baladi", (85, 115), ("lead","harmony","bass","perc_drum")),
    # --- بروفايلات منتجين عالميين (signature styles) ---
    Style("metro_trap", "مترو بومين (تراب مظلم)", "Metro Boomin Trap", "electronic", "trap", "trap", (130, 170), ("lead","chords","bass_808","hihat_rolls","drums")),
    Style("dre_westcoast", "دكتور دريه (ويست كوست)", "Dr. Dre West Coast", "electronic", "classic", "boom_bap", (85, 105), ("lead","keys","bass","drums")),
    Style("finneas_pop", "فينياس (بيدروم بوب)", "Finneas Bedroom Pop", "western", "classic", "ballad_6", (60, 85), ("lead","keys","bass","drums_brush")),
]

# Content that is NOT arranged (cleanup/mix only). Listed so the UI can show it next to the styles.
CLEANUP_ONLY = [{"id": "quran", "name_ar": "قرآن (تنظيف فقط)", "name_en": "Quran (cleanup only)"}]

def register_style(style):
    """Add a style at runtime (rhythm/structure keys must already exist in the engine)."""
    STYLE_LIST[:] = [x for x in STYLE_LIST if x.id != style.id] + [style]
    STYLE_MAP[style.id] = style

def load_user_styles(path=None):
    """Optional %ProgramData%/BeatBot/styles.json: [{id,name_ar,name_en,family,structure,rhythm,bpm:[lo,hi],parts:[..]}].
    Unknown rhythm/structure keys are rejected so a typo can't break generation. Returns ids added."""
    import json, os
    path = path or os.path.join(os.environ.get("ProgramData", os.path.expanduser("~")), "BeatBot", "styles.json")
    added = []
    try: items = json.load(open(path, encoding="utf8"))
    except Exception: return added
    known_r = {x.rhythm for x in STYLE_LIST}; known_s = {x.structure for x in STYLE_LIST}
    for d in items:
        if d.get("rhythm") in known_r and d.get("structure") in known_s and d.get("id") and d.get("name_ar"):
            register_style(Style(d["id"], d["name_ar"], d.get("name_en", d["id"]), d.get("family", "fusion"), d["structure"], d["rhythm"], tuple(d.get("bpm", (90, 120))), tuple(d.get("parts", ("lead", "harmony", "bass", "perc")))))
            added.append(d["id"])
    return added

STYLE_MAP = {s.id: s for s in STYLE_LIST}
FAMILIES = sorted({s.family for s in STYLE_LIST})

def list_styles(family: str | None = None):
    return [s for s in STYLE_LIST if family is None or s.family == family]
