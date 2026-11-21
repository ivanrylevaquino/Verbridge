"""
Romanization service: converts translated text into Latin letters so the reader
can sound it out (Romaji, Pinyin, Revised Romanization and so on).

This module is independent of the translation service. The UI asks two
questions only:
  - should_romanize(language_code)   -> is a romanization section appropriate?
  - romanize(text, language_code)    -> RomanizationResult

DESIGN RULES
  - Whether to romanize is decided by the language's script in config/languages.py.
    Latin-script languages are skipped and the UI hides the section entirely.
  - Romanization never replaces the translated text; the UI shows it underneath.
  - If a library is missing or fails, an "unavailable" result with a clear
    message is returned. Romanization is never invented.

HOW TO ADD OR CHANGE A LANGUAGE
  1. Make sure the language is in config/languages.py with a non-Latin script.
  2. Write a function below that takes the text and returns the romanized string.
     Import the library INSIDE the function so a missing library only affects
     that one language.
  3. Register it in PROVIDERS at the bottom of this file.
"""
import re
from dataclasses import dataclass
from typing import Callable, Dict

from config.languages import get_language

STATUS_OK = "ok"
STATUS_UNAVAILABLE = "unavailable"
STATUS_NOT_NEEDED = "not_needed"   # Latin-script target: the UI shows nothing


@dataclass
class RomanizationResult:
    status: str
    text: str = ""
    scheme: str = ""    # Name of the system used, for example "Hepburn romanization (Romaji)"
    message: str = ""   # Explanation shown to the user when status is "unavailable"

    @property
    def ok(self) -> bool:
        return self.status == STATUS_OK


class LibraryUnavailable(Exception):
    """Raised by a provider function when its library is not installed."""

    def __init__(self, install_hint: str):
        super().__init__(install_hint)
        self.install_hint = install_hint


@dataclass
class RomanizationProvider:
    scheme: str                       # Shown to the user next to the romanized text
    function: Callable[[str], str]    # text in, romanized text out


# ----------------------------------------------------------------------------
# Language-specific providers.
# FUTURE INTEGRATION: Add romanization libraries, APIs, or language-specific
# processing logic by writing another function like these and registering it
# in PROVIDERS further down. An API-based provider would make its HTTP request
# inside its function in exactly the same way.
# ----------------------------------------------------------------------------

def _clean_punctuation(text: str) -> str:
    """Tidy spacing and swap full-width punctuation for plain punctuation."""
    replacements = {"，": ", ", "。": ". ", "！": "! ", "？": "? ", "；": "; ", "：": ": ", "、": ", "}
    for wide, plain in replacements.items():
        text = text.replace(wide, plain)
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def _japanese_to_romaji(text: str) -> str:
    try:
        import pykakasi
    except ImportError:
        raise LibraryUnavailable("pip install pykakasi")
    converter = pykakasi.kakasi()
    words = [item["hepburn"] for item in converter.convert(text)]
    return _clean_punctuation(" ".join(words))


def _chinese_to_pinyin(text: str) -> str:
    try:
        from pypinyin import Style, pinyin
    except ImportError:
        raise LibraryUnavailable("pip install pypinyin")
    # errors=... keeps characters that are not Chinese (numbers, punctuation) unchanged.
    syllables = pinyin(text, style=Style.TONE, errors=lambda chunk: [chunk])
    return _clean_punctuation(" ".join(item[0] for item in syllables))


def _korean_to_revised_romanization(text: str) -> str:
    try:
        from korean_romanizer.romanizer import Romanizer
    except ImportError:
        raise LibraryUnavailable("pip install korean-romanizer")
    return Romanizer(text).romanize()


def _russian_to_latin(text: str) -> str:
    try:
        import cyrtranslit
    except ImportError:
        raise LibraryUnavailable("pip install cyrtranslit")
    return cyrtranslit.to_latin(text, "ru")


def _arabic_to_buckwalter(text: str) -> str:
    try:
        from arabic_buckwalter_transliteration.transliteration import arabic_to_buckwalter
    except ImportError:
        raise LibraryUnavailable("pip install arabic-buckwalter-transliteration")
    return arabic_to_buckwalter(text)


# FUTURE INTEGRATION: Register romanization providers here, keyed by language code
# (the same codes as config/languages.py). Hindi has no entry on purpose, so the
# interface shows an "unavailable" message for it.
PROVIDERS: Dict[str, RomanizationProvider] = {
    "ja": RomanizationProvider("Hepburn romanization (Romaji)", _japanese_to_romaji),
    "zh-CN": RomanizationProvider("Pinyin", _chinese_to_pinyin),
    "zh-TW": RomanizationProvider("Pinyin", _chinese_to_pinyin),
    "ko": RomanizationProvider("Revised Romanization of Korean", _korean_to_revised_romanization),
    "ru": RomanizationProvider("Latin transliteration", _russian_to_latin),
    # Buckwalter maps Arabic letters one-to-one to Latin symbols. It is a transliteration
    # standard, not a pronunciation guide, because Arabic text usually omits short vowels.
    "ar": RomanizationProvider("Buckwalter transliteration (letter by letter, not pronunciation)", _arabic_to_buckwalter),
}


def should_romanize(language_code: str) -> bool:
    """Decide automatically from the language's script. Latin-script languages return False."""
    language = get_language(language_code)
    return language is not None and language.script != "Latin"


def romanization_scheme(language_code: str) -> str:
    """Name of the scheme for a language, or an empty string if no provider is registered."""
    provider = PROVIDERS.get(language_code)
    return provider.scheme if provider else ""


def romanize(text: str, language_code: str) -> RomanizationResult:
    """Romanize text written in the given language, or explain why that is not possible."""
    if not should_romanize(language_code):
        return RomanizationResult(status=STATUS_NOT_NEEDED)

    provider = PROVIDERS.get(language_code)
    if provider is None:
        return RomanizationResult(
            status=STATUS_UNAVAILABLE,
            message="Romanization is not available for this language yet. No provider is registered.",
        )

    try:
        romanized = provider.function(text)
    except LibraryUnavailable as error:
        return RomanizationResult(
            status=STATUS_UNAVAILABLE,
            scheme=provider.scheme,
            message=f"Romanization is unavailable because a required library is not installed ({error.install_hint}).",
        )
    except Exception as error:  # A library failed on this text; report it, never guess.
        return RomanizationResult(
            status=STATUS_UNAVAILABLE,
            scheme=provider.scheme,
            message=f"Romanization failed for this text ({error}).",
        )

    return RomanizationResult(status=STATUS_OK, text=romanized, scheme=provider.scheme)
