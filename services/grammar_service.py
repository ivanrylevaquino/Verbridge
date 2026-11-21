"""
Grammar highlighting service (Experimental).

Visually identifies basic sentence structure components inspired by Grammarly's inline presentation.
Roles: Subject, Verb, Object, Complement, Connector, Modifier.
Note: Kept experimental as requested; does not claim complete cross-language coverage.
"""
from __future__ import annotations

import html
import re
from typing import Dict, Iterable, List, Tuple

GRAMMAR_COLORS: Dict[str, str] = {
    "Subject": "#1d4ed8",     # Blue
    "Verb": "#dc2626",        # Red
    "Object": "#15803d",      # Green
    "Complement": "#7e22ce",  # Purple
    "Connector": "#c2410c",   # Amber
    "Modifier": "#0f766e",    # Teal
}

GRAMMAR_BG_COLORS: Dict[str, str] = {
    "Subject": "rgba(29, 78, 216, 0.12)",
    "Verb": "rgba(220, 38, 38, 0.12)",
    "Object": "rgba(21, 128, 61, 0.12)",
    "Complement": "rgba(126, 34, 206, 0.12)",
    "Connector": "rgba(194, 65, 12, 0.14)",
    "Modifier": "rgba(15, 118, 110, 0.12)",
}

ROLE_COLORS = GRAMMAR_COLORS
ROLE_BG_COLORS = GRAMMAR_BG_COLORS
ROLE_NAMES = list(GRAMMAR_COLORS.keys())

ROLE_EXPLANATIONS: Dict[str, str] = {
    "Subject": "Subject — Topic or performer of the action",
    "Verb": "Verb — Action, state, or predicate relationship",
    "Object": "Object — Recipient of the action",
    "Complement": "Complement — Predicate description completing the clause",
    "Connector": "Connector — Conjunction linking thoughts or clauses",
    "Modifier": "Modifier — Adverb or descriptive detail",
}

# Basic experimental dictionaries for quick inline recognition
_BASIC_PATTERNS = {
    "en": {
        "Connector": {"and", "but", "or", "so", "because", "although", "while", "if", "however", "therefore"},
        "Modifier": {"always", "never", "often", "sometimes", "today", "yesterday", "tomorrow", "now", "very", "quickly", "slowly", "every day", "well"},
        "Subject": {"i", "you", "he", "she", "it", "we", "they", "this", "that"},
        "Verb": {
            "is", "am", "are", "was", "were", "be", "have", "has", "had", "do", "does", "did",
            "will", "would", "can", "could", "eat", "eats", "ate", "drink", "see", "read",
            "write", "speak", "go", "goes", "went", "like", "love", "study", "work", "live"
        },
        "Object": {"me", "him", "her", "us", "them", "apples", "books", "water", "food"}
    },
    "ja": {
        "Connector": {"そして", "しかし", "だが", "でも", "だから", "また", "それから"},
        "Modifier": {"とても", "いつも", "毎日", "昨日", "今日", "明日", "すぐに", "よく"},
        "Subject": {"私", "私は", "僕", "彼は", "彼女は", "誰が", "猫が"},
        "Verb": {"です", "でした", "だ", "ます", "ました", "ません", "食べます", "読みます", "行きます", "します"},
        "Object": {"本を", "りんごを", "水を", "ご飯を", "日本語を"}
    },
    "ko": {
        "Connector": {"그리고", "하지만", "그러나", "그래서", "그런데"},
        "Modifier": {"매우", "항상", "자주", "매일", "어제", "오늘", "내일", "지금", "빨리"},
        "Subject": {"나는", "저는", "우리는", "그는", "그녀는", "친구가"},
        "Verb": {"입니다", "아닙니다", "먹습니다", "갑니다", "합니다", "읽습니다", "좋아합니다"},
        "Object": {"책을", "사과를", "물을", "밥을", "한국어를"}
    },
    "es": {
        "Connector": {"y", "pero", "porque", "aunque", "o", "si", "cuando"},
        "Modifier": {"hoy", "ayer", "mañana", "siempre", "nunca", "muy", "mucho", "bien", "rápidamente", "todos los días"},
        "Subject": {"yo", "tú", "él", "ella", "nosotros", "ellos", "usted"},
        "Verb": {"es", "son", "estoy", "está", "están", "soy", "somos", "tengo", "tiene", "como", "come", "comen", "hablo", "lee", "va"},
        "Object": {"me", "te", "lo", "la", "nos", "los", "las", "manzanas", "libros"}
    }
}


def _match_spans(sentence: str, language_code: str) -> List[Tuple[int, int, str]]:
    lang = (language_code or "en").lower().split("-")[0]
    rules = _BASIC_PATTERNS.get(lang, _BASIC_PATTERNS["en"])

    candidates: List[Tuple[int, int, str]] = []
    for role, words in rules.items():
        for phrase in words:
            # Word boundary search where appropriate
            if lang in ("ja", "zh"):
                pat = re.escape(phrase)
            else:
                pat = r"\b" + re.escape(phrase) + r"\b"
            for m in re.finditer(pat, sentence, flags=re.IGNORECASE):
                candidates.append((m.start(), m.end(), role))

    candidates.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    accepted: List[Tuple[int, int, str]] = []
    for start, end, role in candidates:
        if any(start < p_end and end > p_start for p_start, p_end, _ in accepted):
            continue
        accepted.append((start, end, role))
    return sorted(accepted)


def render_annotated_html(sentence: str, language_code: str = "en") -> str:
    """Render inline HTML with Grammarly-style highlighting chips."""
    if not sentence:
        return ""

    matches = _match_spans(sentence, language_code)
    if not matches:
        return html.escape(sentence)

    pieces: List[str] = []
    cursor = 0
    for start, end, role in matches:
        if start > cursor:
            pieces.append(html.escape(sentence[cursor:start]))

        color = GRAMMAR_COLORS.get(role, "#1e293b")
        bg_color = GRAMMAR_BG_COLORS.get(role, "rgba(30, 41, 59, 0.08)")
        expl = ROLE_EXPLANATIONS.get(role, role)
        text_chunk = html.escape(sentence[start:end])

        pieces.append(
            f'<mark title="{html.escape(expl)}" '
            f'style="color:{color};background-color:{bg_color};border-bottom:2px solid {color};'
            f'padding:2px 5px;margin:0 1px;border-radius:4px;font-weight:600;display:inline-block;line-height:1.4;cursor:default;">'
            f'{text_chunk}'
            f'</mark>'
        )
        cursor = end

    if cursor < len(sentence):
        pieces.append(html.escape(sentence[cursor:]))

    return "".join(pieces)


def grammar_legend() -> List[Tuple[str, str, str, str]]:
    """Return list of (Role, Color, BgColor, Explanation)."""
    return [
        (role, GRAMMAR_COLORS[role], GRAMMAR_BG_COLORS[role], ROLE_EXPLANATIONS[role])
        for role in ["Subject", "Verb", "Object", "Complement", "Connector", "Modifier"]
    ]
