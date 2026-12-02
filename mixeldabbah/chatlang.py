"""Per-message language mirroring + the About credit (verbatim, user's own words)."""
import re
CREDIT_AR = "تم تطويري من المهندس اسلام دباح"
GREETING_AR = "ازيك يا إسلام، عامل إيه النهارده؟ أنا BeatBot، قولي إيه اللي في دماغك ونبدأ."

def onboarding_message():
    """Opening chat message: warm Egyptian greeting, credit line under it."""
    return GREETING_AR + "\n" + CREDIT_AR
PHONE = "01091103633"

def detect_lang(text):
    """'ar' if Arabic letters outnumber Latin letters in THIS message, else 'en'. Ties/empty -> 'ar'."""
    ar = len(re.findall(r"[\u0600-\u06FF]", text)); en = len(re.findall(r"[A-Za-z]", text))
    return "en" if en > ar else "ar"

def reply_language_instruction(text):
    return ("Reply in English only, casual and direct." if detect_lang(text) == "en"
            else "رد بالعامية المصرية بس، طبيعي ومباشر.")
