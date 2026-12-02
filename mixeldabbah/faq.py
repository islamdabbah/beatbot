"""Offline how-to help (no internet, no LLM). Fixed keyword matching: honest limit.
Answers are written by the author (Egyptian Arabic); they describe the plugin's own flow only.
No match -> returns None and the caller says it did not understand."""
from .arrangement_flow import norm_ar
FAQ = [
 (["ازاي", "ابدا", "ابدأ", "ابتدي", "how do i start", "start"], "ابدأ بالشات: قولي المقام والنغمة والستايل والآلات اللي في دماغك، أو حمّل صوتك وأنا أسمعه وأحدد المقام. هعملك 3 أشكال تسمعهم وتختار."),
 (["اختار", "اختيار", "الشكل", "pick option"], "اسمع الأشكال وقولي رقم اللي عجبك (1 أو 2 أو 3)، أو قولي 'غيرهم' وأعمل غيرهم."),
 (["تراك", "الباص", "الاورج", "الليد", "track", "عدل", "اعدل", "غير التراك"], "قولي اسم التراك واللي مش عاجبك، زي: 'الباص مش حلو' أو 'الاورج زحمة، اهدى' أو 'الليد وطي'. هغيّر التراك ده بس وأسيب الباقي."),
 (["اوتوتيون", "autotune", "auto-tune", "melodyne"], "بعد ما أسمع صوتك بطلعلك Key و Scale والنوتات اللي تفعّلها في الأوتوتيون. لو المقام فيه ربع تون هحذرك لأن الأوتوتيون العادي ما يمسكوش."),
 (["ميكس", "ماستر", "mix", "master"], "بعد ما تختار الشكل قولي 'ميكس وماستر' وأنا أشتغل بالبلجنز المنصّبة عندك بس. اللي ناقص هقولك عليه كتوصية."),
 (["ميدي", "midi", "اسحب", "drag", "داو", "daw", "fl"], "ملفات الميدي بتتحفظ في مجلد كل شكل. اسحبها على تراكات الـ DAW بتاعك. (الطريقة اللي هتفضل: سحب ولا نسخة لكل تراك، لسه بنتفق عليها)."),
 (["مرجع", "يوتيوب", "youtube", "reference"], "قولي اسم أغنية أو فنان، هعرضلك نتايج بالصور، تشغّل وتختار 'هي دي'. لو لأ، دوّر بنفسك في شاشة البحث."),
 (["قران", "قرآن", "quran", "تلاوه", "تلاوة"], "القرآن: تنضيف بس (دوشة وصدى)، من غير ما المس الطبقة أو التوقيت."),
 (["لغه", "لغة", "language", "انجليزي", "english", "dark", "دارك"], "من زرار الإعدادات (الترس) تغيّر اللغة وتشغّل الدارك."),
]
def answer(text):
    t = norm_ar(text.lower())
    best = None
    for keys, ans in FAQ:
        hits = sum(1 for k in keys if norm_ar(k.lower()) in t)
        if hits and (best is None or hits > best[0]): best = (hits, ans)
    return best[1] if best else None
