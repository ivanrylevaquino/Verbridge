"""
Language list used by the translator and the romanization module.

CONFIGURATION: To add a language, add one line to LANGUAGES below.
  - code:   the code your translation API expects (check its documentation)
  - name:   the label shown in the dropdowns
  - script: "Latin" for languages written in the Latin alphabet, otherwise any
            other word (for example "Cyrillic"). Every language whose script is
            not "Latin" automatically gets a romanization section in the interface.
"""
from dataclasses import dataclass

# Special value for the source dropdown. Only works if your translation API supports detection.
AUTO_DETECT_CODE = "auto"
AUTO_DETECT_NAME = "Detect language"


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    script: str = "Latin"


LANGUAGES = [
    Language("en", "English"),
    Language("es", "Spanish"),
    Language("fr", "French"),
    Language("de", "German"),
    Language("it", "Italian"),
    Language("pt", "Portuguese"),
    Language("id", "Indonesian"),
    Language("tl", "Filipino"),
    Language("ceb", "Cebuano"),
    Language("vi", "Vietnamese"),
    Language("tr", "Turkish"),
    Language("ja", "Japanese", "Japanese"),
    Language("zh-CN", "Chinese (Simplified)", "Han"),
    Language("zh-TW", "Chinese (Traditional)", "Han"),
    Language("ko", "Korean", "Hangul"),
    Language("ru", "Russian", "Cyrillic"),
    Language("ar", "Arabic", "Arabic"),
    # Hindi is listed on purpose without a romanization provider so you can see the
    # "romanization unavailable" message. See services/romanization_service.py to add one.
    Language("hi", "Hindi", "Devanagari"),
]

_BY_CODE = {language.code: language for language in LANGUAGES}


def get_language(code: str):
    """Return the Language for a code, or None if the code is not in LANGUAGES."""
    return _BY_CODE.get(code)


def language_name(code: str) -> str:
    """Return the display name for a code (the auto-detect option is handled too)."""
    if code == AUTO_DETECT_CODE:
        return AUTO_DETECT_NAME
    language = get_language(code)
    return language.name if language else code
