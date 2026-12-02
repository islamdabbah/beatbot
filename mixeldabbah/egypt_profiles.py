"""Egyptian engineers / arrangers / producers named by Islam.

صراحة: الأسماء والأدوار والأعمال المذكورة جاية من قايمة إسلام نفسها. مفيش
"بصمة صوتية" موثقة لكل شخص اتحللت من سيشناته أو من مقابلاته. لذلك كل بروفايل
بيربط الشخص بستايل/لون قريب من اللي اشتغل فيه (genre_defaults = استنتاج)
ومحدد signature_verified = False. لو إسلام عنده معلومة أدق عن حد، تتعدل هنا.
"""

def _p(name, role, works, styles):
    return {"name": name, "role": role, "listed_works": works,
            "genre_defaults": styles, "signature_verified": False}

POP = ["wagdy_pop", "hosny_pop"]
EGYPT_PROFILES = {
    # ميكس وماستر
    "hany_mahrous": _p("هاني محروس", "ميكس/ماستر", "عمرو دياب، شيرين، تامر حسني، بهاء سلطان", POP),
    "amir_mahrous": _p("أمير محروس", "ميكس/ماستر", "أغاني مصرية وعربية", POP),
    "maher_salah": _p("ماهر صلاح", "ميكس/ماستر", "أعمال مع كبار النجوم", POP),
    "khaled_sanad": _p("خالد سند", "ميكس/ماستر", "الجيل الحالي", POP),
    "galal_fahmy": _p("جلال فهمي", "ميكس/ماستر", "بوب ودراما وأغاني حديثة", POP),
    "elie_barber": _p("إيلي بربر", "ميكس/صوت", "عمرو دياب", POP),
    "rami_samir": _p("رامي سمير", "ميكس/ماستر", "", POP),
    "ahmed_gouda": _p("أحمد جودة", "ميكس/ماستر", "", POP),
    # موزعين
    "tamim": _p("تميم", "توزيع", "", POP),
    "touma": _p("توما", "توزيع", "", POP),
    "hassan_shafei": _p("حسن الشافعي", "توزيع", "", ["classic_tarab", "wagdy_pop"]),
    "nader_hamdy": _p("نادر حمدي", "توزيع", "", POP),
    "ahmed_ibrahim": _p("أحمد إبراهيم", "توزيع", "", POP),
    "tarek_madkour": _p("طارق مدكور", "توزيع", "", POP),
    "osama_elhendy": _p("أسامة الهندي", "توزيع", "", POP),
    "adel_haky": _p("عادل حقي", "توزيع", "", POP),
    "ahmed_adel": _p("أحمد عادل", "توزيع", "", POP),
    "fahd": _p("فهد", "توزيع", "", POP),
    # تراب/شعبي/مهرجانات
    "molotof": _p("مولوتوف", "إنتاج تراب/مهرجانات", "", ["sasa_mahragan", "metro_trap"]),
    "elwaily": _p("الوايلي", "إنتاج مهرجانات", "", ["sasa_mahragan"]),
    "klobex": _p("كولبيكس", "إنتاج مهرجانات", "توزيع لعصام صاصا", ["sasa_mahragan"]),
    "lil_baba": _p("ليل بابا", "إنتاج تراب", "", ["metro_trap", "sasa_mahragan"]),
    "figo": _p("فيجو الدخلاوي", "إنتاج مهرجانات", "", ["sasa_mahragan"]),
    "islam_sasou": _p("إسلام ساسو", "إنتاج مهرجانات", "", ["sasa_mahragan"]),
    "kimo_eldib": _p("كيمو الديب", "إنتاج مهرجانات", "توزيع لعصام صاصا", ["sasa_mahragan"]),
    # قايمة إسلام 1:07 (موزعين إضافيين)
    "amin_nabil": _p("أمين نبيل", "توزيع بوب/دراما", "", POP),
    "wesam_abdelmoneim": _p("وسام عبد المنعم", "توزيع بوب/دراما", "", POP),
    "dj_totti": _p("DJ Totti", "إنتاج تراب/دريل", "", ["trap", "drill"]),
    "rashed": _p("راشد", "إنتاج تراب/دريل", "", ["drill", "trap"]),
    "qot_karmoz": _p("قط كرموز", "صوت شارع/مهرجانات", "", ["sasa_mahragan", "mahragan"]),
    "mando": _p("ماندو العالمي", "صوت شارع/مهرجانات", "", ["sasa_mahragan", "mahragan"]),
    "sadat": _p("سادات", "صوت شارع/مهرجانات", "", ["sasa_mahragan", "mahragan"]),
    "bassem_mounir": _p("باسم منير", "شعبي طربي (صاجات، طبلة، أورغ شعبي)", "", ["elabd_shaabi", "shaabi_pop"]),
    "ashraf_elprince": _p("أشرف البرنس", "شعبي طربي (صاجات، طبلة، أورغ شعبي)", "", ["elabd_shaabi", "shaabi_pop"]),
}

def egypt_guide(pid):
    p = EGYPT_PROFILES[pid]
    L = [f"== {p['name']} — {p['role']} ==",
         "(ملاحظة صريحة: مفيش بصمة صوتية موثقة متحللة لهذا الشخص؛ الربط بالستايل استنتاج)"]
    if p["listed_works"]:
        L.append("أعمال مذكورة في قايمتك: " + p["listed_works"])
    L.append("الستايلات القريبة: " + "، ".join(p["genre_defaults"]))
    return "\n".join(L)
