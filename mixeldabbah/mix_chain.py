"""Mix/master chain built ONLY from the user's scanned plugin inventory.
Never names a plugin he does not have in the chain. Missing categories become
recommendations (free first) he can accept or ignore.
Free recommendations: 'verified' = the developer page was fetched on 2 Dec 2026;
the rest are from memory, so the chatbot must say "check before downloading"."""
CATEGORY_KEYWORDS = {
    "eq": ["eq", "pro-q", "nova", "equaliz", "fabfilter pro-q", "ozone"],
    "compressor": ["comp", "kotelnikov", "1176", "la-2a", "dynamics", "pro-c", "limiter"],
    "reverb": ["reverb", "verb", "valhalla", "room", "hall", "plate"],
    "limiter": ["limit", "maximiz", "l2", "ozone", "loudmax", "pro-l"],
    "delay": ["delay", "echo"],
    "saturator": ["satur", "tape", "distort", "decapitator"],
}
FREE_RECS = {
    "eq": ("TDR Nova", "https://www.tokyodawn.net/tdr-nova/free/", True),
    "compressor": ("TDR Kotelnikov", "https://www.tokyodawn.net/tdr-kotelnikov/Download/", True),
    "reverb": ("Valhalla Supermassive", None, False),
    "limiter": ("LoudMax", None, False),
}
CHAIN_ORDER = ["eq", "compressor", "saturator", "reverb", "delay", "limiter"]

def build_chain(plugins, need=("eq", "compressor", "reverb", "limiter")):
    fx = [p for p in plugins if p.get("kind") != "instrument"]
    chain, missing = [], []
    used = set()
    for cat in [c for c in CHAIN_ORDER if c in need]:
        hit = None
        for p in fx:
            n = p["name"].lower()
            if p["name"] not in used and any(k in n for k in CATEGORY_KEYWORDS[cat]):
                hit = p; break
        if hit:
            used.add(hit["name"]); chain.append({"category": cat, "plugin": hit["name"],
                                                 "kind_source": hit.get("kind_source")})
        else:
            missing.append(cat)
    recs = []
    for cat in missing:
        if cat in FREE_RECS:
            name, url, ver = FREE_RECS[cat]
            recs.append({"category": cat, "name": name, "url": url, "verified": ver,
                         "text_ar": f"لو عندك {name} ({cat}) النتيجة هتبقى أحسن، مجاني. حمّله لو حابب.",
                         "text_en": f"If you had {name} ({cat}) the result would be better. Free. Your call."})
    return {"chain": chain, "missing": missing, "recommendations": recs}
