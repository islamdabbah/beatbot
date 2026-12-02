# Plugin suggestion (his rule, Dec 2): when the engine needs an instrument the
# user does NOT have installed, it SUGGESTS - "لو حملت ده النتيجة هتبقى أحسن" -
# and waits. NEVER downloads or forces anything; his choice, his pace.
# Only well-known FREE plugins are ever suggested.

FREE_SUGGESTIONS = {
    "keys":  ("Keyzone Classic", "بيانو نظيف ومجاني، هيفرق في الأغاني الرومانسية"),
    "bass":  ("Ample Bass P Lite", "باس حقيقي مجاني، أحسن بكتير من أي باس ميدي"),
    "strings": ("Spitfire LABS Strings", "أوتار مجانية بجودة استوديو، هتغني الفرقة"),
    "oud":   ("Ample Oud Lite", "عود مجاني، لو المقام شرقي هيبقى أصيل أكتر"),
    "nay":   ("Spitfire LABS Frozen Strings / أي ناي مجاني", "ناي حقيقي بيحسسك بالطرب"),
}

def suggest_missing(roles, plugins):
    """roles the plan wants, plugins = scan_plugins() output (local-only rule stays:
    matching uses only what's installed; this only REPORTS what is missing)."""
    have = " ".join(p.get("name", "").lower() for p in plugins)
    out = []
    for role in roles:
        if role in have:
            continue
        name, why = FREE_SUGGESTIONS.get(role, (None, None))
        if name:
            out.append({"role": role, "plugin": name, "why_ar": why})
    return out

def suggestion_message_ar(missing):
    if not missing:
        return "كل الآلات اللي محتاجها موجودة عندك، هكمل بيها."
    lines = ["ممكن أشغل بس الموجود عندك عادي، بس لو حابب نتيجة أحسن:"]
    for m in missing:
        lines.append(f"- لو حمّلت {m['plugin']} (مجاني): {m['why_ar']}")
    lines.append("براحتك خالص، لو حمّلت أي واحد فيهم قولي وأنا أكمل من مكاني.")
    return "\n".join(lines)
