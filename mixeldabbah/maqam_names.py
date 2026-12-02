"""Arabic display names for every maqam/scale id in maqam.MAQAMAT (so narration never shows English ids)."""
AR = {"rast": "راست", "mahur": "ماهور", "nairuz": "نيروز", "suznak": "سوزناك", "yakah": "يكاه", "dalanshin": "دلنشين",
 "bayati": "بياتي", "bayati_shuri": "بياتي شوري", "hussaini": "حسيني", "nahfat": "نهفت", "ushaq_masri": "عشاق مصري",
 "hijaz": "حجاز", "hijazkar": "حجاز كار", "shadd_araban": "شد عربان", "shahnaz": "شاهناز", "suzidil": "سوزدلارا", "zanjaran": "زنجران",
 "kurd": "كرد", "hijazkar_kurd": "حجاز كار كرد", "nahawand": "نهاوند", "nahawand_murassa": "نهاوند مرصع", "nikriz": "نكريز",
 "nawa_athar": "نوى أثر", "athar_kurd": "أثر كرد", "sikah": "سيكا", "huzam": "هزام", "iraq": "عراق", "bastanikar": "بستنكار",
 "mustaar": "مستعار", "rahat_al_arwah": "راحة الأرواح", "saba": "صبا", "saba_zamzam": "صبا زمزم", "ajam": "عجم",
 "jiharkah": "جهاركاه", "shawq_afza": "شوق أفزا", "ionian": "أيونيان (ماجور)", "dorian": "دوريان", "phrygian": "فريجيان",
 "lydian": "ليديان", "mixolydian": "ميكسوليديان", "aeolian": "إيوليان (مينور)", "locrian": "لوكريان",
 "harmonic_minor": "مينور هارموني", "melodic_minor": "مينور ميلودي", "harmonic_major": "ماجور هارموني",
 "double_harmonic": "دبل هارموني", "phrygian_dominant": "فريجيان دومينانت", "major_pentatonic": "خماسي ماجور",
 "minor_pentatonic": "خماسي مينور", "blues": "بلوز", "whole_tone": "سلم الأتونات الكاملة"}
def ar(m): return AR.get(m, m)

def style_ar(sid):
    try:
        from . import styles as ST
        st = ST.STYLE_MAP.get(sid); return st.name_ar if st else sid
    except Exception:
        return sid
def part_ar(part):
    from .track_revise import AR as P
    return P.get(part, part)
