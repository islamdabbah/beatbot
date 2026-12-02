"""Per-part instrument labels, bilingual (Arabic/English UI), with
'drag this MIDI onto instrument X' guidance."""

PART_INFO = {
    "lead": {
        "en": "Lead melody - drag this MIDI onto: Oriental Organ / Mizmar / Ney / Oud",
        "ar": "اللحن الرئيسي - اسحب ملف الميدي ده على: أورج شرقي / مزمار / ناي / عود",
        "suggested": ["Oriental Organ", "Mizmar", "Ney", "Oud", "Saz"],
        "suggested_ar": ["أورج شرقي", "مزمار", "ناي", "عود", "ساز"],
    },
    "chords": {
        "en": "Chords/harmony - drag this MIDI onto: Oriental Organ (left hand) / Accordion / Strings",
        "ar": "الكوردات - اسحب ملف الميدي ده على: أورج شرقي (إيد شمال) / أكورديون / كمان",
        "suggested": ["Oriental Organ", "Accordion", "Strings"],
        "suggested_ar": ["أورج شرقي", "أكورديون", "كمان"],
    },
    "bass": {
        "en": "Bass - drag this MIDI onto: Electric Bass / Organ Pedal",
        "ar": "الباص - اسحب ملف الميدي ده على: باص جيتار / بيدال أورج",
        "suggested": ["Electric Bass", "Organ Pedal"],
        "suggested_ar": ["باص جيتار", "بيدال أورج"],
    },
    "rhythm": {
        "en": "Rhythm - drag this MIDI onto: Tabla/Darbuka kit (doum/tak)",
        "ar": "الإيقاع - اسحب ملف الميدي ده على: طبلة/دربوكة (دوم/تك)",
        "suggested": ["Tabla", "Darbuka", "Riq"],
        "suggested_ar": ["طبلة", "دربوكة", "رق"],
    },
}

MAQAM_NAMES_AR = {
    "kurd": "كورد", "hijaz": "حجاز", "nahawand": "نهاوند", "rast": "راست",
    "bayati": "بياتي", "saba": "صبا", "ajam": "عجم", "sikah": "سيكا",
}

def part_label(part, lang="ar"):
    return PART_INFO[part][lang]
