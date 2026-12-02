"""Channel school: arrangement / mix / master patterns studied from the
YouTube channels Islam named, encoded as honest rule-based presets.

مصدر كل معلومة مكتوب صراحة:
- "curriculum": من عناوين حلقات القناة المنشورة (منهج متأكد منه).
- "standard": قيم بداية قياسية في المجال، مش منقولة حرفيًا من فيديو معين.
ترجمة الشروحات الصوتية نفسها لم تكن متاحة آليًا، فلا قيم محددة منسوبة لحلقة بعينها
إلا الترتيب والمواضيع المنشورة.

Channels:
- wagdy   أحمد وجدي (@ahmedwagdy1) — توزيع بوب مصري + كورس مكس/ماستر
- negm    نجم دا بروديوسر (@negmdaproducer) — برمجة درامز، لايرنج، مكس روك وبوب
- sharp11 شارب 11 (@sharp11studio) — سلسلة ميكس الأغنية: جين ستيجنج→ماستر
- karem   كارم مطر (@karemmatar) — مقسوم مصري، خامات شرقية، إيقاعات كيوبيس
"""

# ترتيب خطوات التوزيع (منهج أحمد وجدي: صناعة أغنية من الصفر، حلقات 1-20 — curriculum)
WAGDY_ARRANGE_STEPS = [
    "1) لحّن الكلام أولاً قبل أي توزيع (اللحن يقود كل حاجة)",
    "2) ابدأ التوزيع بالكوردات (تراك الكوردات هو الهيكل)",
    "3) ضيف الإيقاعات بعد الكوردات",
    "4) ابنِ خط البيز ومشيه مع الدرامز (البيز يتبع الكيك)",
    "5) زوّد الجيتارات",
    "6) التعديلات المهمة (مراجعة وتنضيف)",
    "7) سجّل اللايفات (كمنجات وآلات حية فوق المبرمج)",
    "8) سجّل الغناء بعد ما التوزيع يخلص",
    "9) ابدأ المكس: بيز → جيتارات → صوت المطرب → افكتات",
    "10) الماستر في الآخر، واسمع على مرجع (Reference Track) قبل التسليم",
]

# سلاسل المكس/الماستر — ترتيب الحلقات المنشور (curriculum) + قيم بداية قياسية (standard)
MIX_CHAINS = {
    "wagdy_pop": {
        "title": "مكس بوب مصري (منهج أحمد وجدي — المستوى الثالث)",
        "source": "ترتيب حلقات كورس التوزيع المستوى الثالث المنشورة",
        "chain": [
            ("Gain Staging", "اضبط مستوى كل تراك يدخل القناة حوالي -18dBFS (standard)"),
            ("Compressor", "ابدأ ratio 3:1، attack متوسط، release يتنفس مع الإيقاع (standard)"),
            ("EQ", "نضّف الأول (قصّ التراب) وبعدها جمّل — جزأين زي الكورس (curriculum)"),
            ("Reverb & Delay", "ريفيرب للمساحة وديلاي متزامن مع سرعة الأغنية (curriculum)"),
            ("Automation", "حرّك المستويات والافكتات على طول الأغنية (curriculum)"),
            ("Vocal Mix", "صوت المطرب له سلسلة لوحده بعد مكس الموسيقى (curriculum)"),
        ],
    },
    "sharp11_full": {
        "title": "سلسلة ميكس الأغنية (شارب 11 — 5 أجزاء)",
        "source": "عناوين أجزاء السلسلة المنشورة",
        "chain": [
            ("1) Gain Staging + Balance", "التوازن قبل أي افكت — الجزء الأول (curriculum)"),
            ("2) EQ + Compression", "الجزء الثاني (curriculum)"),
            ("3) Saturation + Spatial", "تشبّع وموضعة ستيريو — الجزء الثالث (curriculum)"),
            ("4) Reverb + Delay + Automation", "الجزء الرابع (curriculum)"),
            ("5) Mastering", "الجزء الخامس (curriculum)"),
        ],
    },
    "master": {
        "title": "ماستر (أحمد وجدي حلقتا 17-18 + سلسلة شارب 11)",
        "source": "مواضيع الحلقات المنشورة؛ القيم بداية قياسية",
        "chain": [
            ("EQ تصحيحي", "قصّ تحت 30Hz، معالجة تراكم 200-400Hz لو لزم (standard)"),
            ("Multiband Compression", "تحكم في النطاقات من غير ما تخنق — شارب 11 شرحها منفصلة (curriculum)"),
            ("Saturation", "دفء خفيف (curriculum — شارب 11 عنده سلسلة Saturation)"),
            ("Limiter", "سقف -1dBTP، واستهدف حوالي -14 LUFS للمنصات (standard)"),
            ("Reference", "قارن بمرجع تجاري قبل التسليم — وجدي خصّص ليها حلقة (curriculum)"),
        ],
    },
}

# قيم بداية لكل آلة — قياسية في المجال (standard)، مرتبة على مدرسة القنوات
INSTRUMENT_MIX = {
    "vocals":  {"name": "صوت المطرب", "hpf": "80-100Hz", "comp": "ratio 3:1", "note": "سلسلة لوحده (وجدي حلقة 15)، دي-إسر حوالي 5-7kHz (standard)"},
    "darbuka": {"name": "طبلة/دربوكة", "hpf": "100Hz", "presence": "4-5kHz", "note": "مكس الطبلة جوه المقسوم — نجم شرحها منفصلة (curriculum)"},
    "kick":    {"name": "كيك", "hpf": "30Hz", "note": "البيز يمشي مع الكيك (وجدي + نجم — curriculum)"},
    "bass":    {"name": "بيز", "hpf": "30Hz", "comp": "ratio 4:1", "note": "بناء خط البيز وطبقاته — نجم حلقات 24-26 (curriculum)"},
    "strings": {"name": "كمنجات", "hpf": "150-250Hz", "note": "تسجيل الكمنجات لايف فوق المبرمج — كارم مطر + وجدي (curriculum)"},
    "guitars": {"name": "جيتارات", "hpf": "80-120Hz", "note": "مكس الجيتارات بعد البيز (وجدي حلقة 13)"},
    "pads":    {"name": "بادات", "note": "تصميم البادات والبلَك — نجم حلقات 31-32 (curriculum)"},
}

# إيقاع المقسوم المصري (كارم مطر خصّصه بفيديو — curriculum أنه مركز أسلوبه)
KAREM_NOTES = [
    "المقسوم هو العمود: ابرز الدُم الأول ووضّح التكات (curriculum)",
    "ركّب خامات الإيقاع الشرقي فوق بعضها (sampling — كارم شرحها على كيوبيس)",
    "سجّل/لاير الكمنجات لايف فوق المكتبة لمزيد من الحقيقة (curriculum)",
]

NEGM_NOTES = [
    "برمجة الدرامز على طبقات (حلقات 11-19 — curriculum)",
    "اللايرنج: طبّق الصوت فوق بعضه باحتراف (حلقات 22-23)",
    "بناء خط البيز خطوة خطوة (حلقات 24-26)",
    "الترانزيشنز بين المقاطع (حلقات 27-28)",
]

# مراجع الأغاني لكل لون — من قنوات الأغاني اللي إسلام بعتها (genre-reference)
GENRE_REFERENCES = {
    "tamer_ballad": {
        "channel": "Tamer Ashour (@tamerashour)",
        "songs": ["وصولي", "مراية الحب", "تمنياتي", "إحساسي بيك", "مكاني الصح", "مش فارقلي"],
        "arrangement": [
            "بوب رومانسي مصري: بيانو/كوردات هادية في المقدمة والكوبليه",
            "كمنجات تكبر في الكورس، وإيقاع واحدة/مقسوم بطيء",
            "البيز ثابت وبسيط تحت الكوردات، واللحن هو البطل",
        ],
    },
    "sasa_mahragan": {
        "channel": "Essam Sasa (@esamsassa)",
        "songs": ["غلبان وأمان للبشر", "يا صباح عنابي", "أنا الزعيم", "كلها مستنظرة"],
        "arrangement": [
            "مهرجانات: إيقاع صعيدي/مقسوم سريع 128-145 BPM",
            "بيز 808 تقيل + سينث ليد حاد، توزيعات كيمو الديب/كلوبيكس",
            "بنية مباشرة: مقدمة قصيرة ← كورس سريع للرقص",
        ],
    },
    "elabd_shaabi": {
        "channel": "El Abd Production (@-elabdproduction)",
        "songs": ["سيدة النساء — أمين خطاب", "قلبي محارب", "كنت بطبطب عليا"],
        "arrangement": [
            "شعبي مودرن: مقسوم متوسط 100-130 مع كيت درامز + طبلة",
            "أورج/أكورديون ليد مع كمنجات، توزيعات إسلام فتحي وطه الحكيم",
        ],
    },
    "hosny_pop": {
        "channel": "Tamer Hosny (@tamerhosny)",
        "songs": ["مش هتكرر", "قال فاكرني", "Two Crazy People (feat. Yasmina El Abd)"],
        "arrangement": [
            "بوب مصري تجاري: كوردات بيانو/أورج + كمنجات واسعة في الكورس",
            "مقسوم/إيقاع بوب متوسط 90-125، بيز ماشي مع الكيك",
        ],
    },
}


def school_guide(style_id: str) -> str:
    """Arabic mix/arrangement guide for a style id."""
    lines = []
    if style_id in GENRE_REFERENCES:
        g = GENRE_REFERENCES[style_id]
        lines.append(f"== مرجع اللون: {g['channel']} ==")
        lines.append("أغاني مرجعية: " + "، ".join(g["songs"]))
        lines += [f"- {x}" for x in g["arrangement"]]
        lines.append("")
    if style_id in ("wagdy_pop", "shaabi_pop", "classic_tarab", "baladi", "saidi"):
        lines.append("== منهج التوزيع (أحمد وجدي) ==")
        lines += WAGDY_ARRANGE_STEPS
        lines.append("")
        ch = MIX_CHAINS["wagdy_pop"]
        lines.append(f"== {ch['title']} ==")
        lines += [f"- {k}: {v}" for k, v in ch["chain"]]
    elif style_id == "karem_maqsum":
        lines.append("== مدرسة كارم مطر (مقسوم مصري) ==")
        lines += KAREM_NOTES
        lines.append("")
        ch = MIX_CHAINS["wagdy_pop"]
        lines.append(f"== {ch['title']} ==")
        lines += [f"- {k}: {v}" for k, v in ch["chain"]]
    elif style_id == "negm_layered":
        lines.append("== مدرسة نجم دا بروديوسر ==")
        lines += NEGM_NOTES
        lines.append("")
        ch = MIX_CHAINS["sharp11_full"]
        lines.append(f"== {ch['title']} ==")
        lines += [f"- {k}: {v}" for k, v in ch["chain"]]
    else:
        ch = MIX_CHAINS["sharp11_full"]
        lines.append(f"== {ch['title']} ==")
        lines += [f"- {k}: {v}" for k, v in ch["chain"]]
    m = MIX_CHAINS["master"]
    lines.append("")
    lines.append(f"== {m['title']} ==")
    lines += [f"- {k}: {v}" for k, v in m["chain"]]
    lines.append("")
    lines.append("== إعدادات بداية لكل آلة (قيم قياسية في المجال) ==")
    for k, d in INSTRUMENT_MIX.items():
        row = f"- {d['name']}: "
        row += ", ".join(f"{kk}={vv}" for kk, vv in d.items() if kk not in ("name", "note"))
        row += f" — {d['note']}"
        lines.append(row)
    return "\n".join(lines)
