"""Dialect & style auto-detection + arrangement completion.

كشف اللهجة/اللون (heuristic — قواعد كلمات وإيقاع، مش تدريب ML):
- classify_lyrics: يخمّن اللهجة من كلمات مميزة لكل لهجة.
- suggest_style: يقترح ستايل توزيع من السرعة/الإيقاع/المقام أو اللهجة.
- complete_arrangement: ياخد لحن جاهز (MIDI) ويكمّل حواليه الأجزاء الناقصة
  (بيز، كوردات، كمنجات، إيقاع) على حسب قالب الستايل.
"""
from .styles import STYLE_MAP

DIALECT_KEYWORDS = {
    "egyptian":  ["عايز", "كده", "ليه", "ايه", "اوي", "لسه", "خالص", "بقى", "عندك", "مش", "دلوقتي", "بتاع", "قوي", "يا عم", "مصر"],
    "iraqi":     ["شلون", "مو", "خوش", "اكو", "هسة", "كلش", "زين", "گلبي", "عمي", "بغداد", "وياك", "دخيلك"],
    "khaleeji":  ["وين", "ابي", "أبغى", "شوي", "الحين", "مره", "وايد", "ترى", "عيل", "يا هلا", "خذ", "شفيك", "الخليج"],
    "levant":    ["شو", "كيف", "هيك", "هلق", "كتير", "بدي", "منيح", "حبيبي", "شام", "بيروت", "عم"],
    "moroccan":  ["بغيت", "كيدير", "دابا", "واش", "بزاف", "مزيان", "ديال", "غادي", "المغرب"],
    "sudanese":  ["شنو", "كدا", "ساكت", "الزول", "برضو", "السودان", "يا زول"],
}

DIALECT_STYLE = {
    "egyptian": ["wagdy_pop", "hosny_pop", "shaabi_pop", "sasa_mahragan", "tamer_ballad", "elabd_shaabi"],
    "iraqi":    ["iraqi", "iraqi_slow"],
    "khaleeji": ["khaleeji"],
    "levant":   ["levant_dabke", "levant_pop"],
    "moroccan": ["moroccan_rai"],
    "sudanese": ["sudanese"],
}

DIALECT_NAMES_AR = {
    "egyptian": "مصري", "iraqi": "عراقي", "khaleeji": "خليجي",
    "levant": "شامي", "moroccan": "مغربي", "sudanese": "سوداني",
}


def classify_lyrics(text):
    """Guess the dialect from lyric words. Returns (dialect, score, matched_words)."""
    scores = {}
    for dialect, words in DIALECT_KEYWORDS.items():
        hits = [w for w in words if w in text]
        if hits:
            scores[dialect] = (len(hits), hits)
    if not scores:
        return None, 0, []
    best = max(scores.items(), key=lambda kv: kv[1][0])
    return best[0], best[1][0], best[1][1]


def suggest_style(maqam=None, bpm=None, dialect=None, rhythm=None):
    """Suggest a style id from musical features or dialect. Heuristic rules."""
    if dialect and dialect in DIALECT_STYLE:
        cands = DIALECT_STYLE[dialect]
        if bpm:
            # اختار الأقرب للسرعة داخل لهجته
            def mid(s): return sum(STYLE_MAP[s].bpm) / 2
            return min(cands, key=lambda s: abs(mid(s) - bpm))
        return cands[0]
    if bpm is not None:
        if bpm >= 126 and rhythm in ("saidi", "maqsum"):
            return "sasa_mahragan"
        if bpm <= 95 and rhythm in ("wahda", "wahda_slow"):
            return "tamer_ballad"
        if rhythm == "dabke":
            return "levant_dabke"
        if rhythm == "khaleeji":
            return "khaleeji"
        if 95 <= bpm <= 125 and rhythm == "maqsum":
            return "wagdy_pop"
    return "classic_tarab"


def complete_arrangement(melody_events, maqam, root, style_id, bars=8, seed=42):
    """Build the missing arrangement parts around a given melody.

    melody_events: [(pitch, vel, dur_ticks, at_ticks), ...] — اللحن الجاهز.
    يرجّع dict أجزاء (بدون lead لأنه جاي من اللحن) + bpm.
    صراحة: اكتشاف الآلات الناقصة من الصوت نفسه مش ممكن من غير فصل مصادر،
    فالإكمال بيتم على أساس قالب الستايل المرجعي.
    """
    from .midi_engine import full_song_any
    parts, bpm, struct = full_song_any(maqam, root, style_id, seed=seed)
    out = {k: v for k, v in parts.items() if k != "lead"}
    out["lead_melody"] = list(melody_events)
    return out, bpm, struct
