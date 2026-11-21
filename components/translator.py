"""
WordCups Multilingual Writing & Translation Workspace.

Core Concept:
  - Cups are language-specific writing windows displayed side by side.
  - Users write in one language Cup and translate content into the other Cups.
  - Users can edit any Cup directly and use it as the source for translation.
  - Sentence structure is visually explained using Grammarly-inspired inline highlighting.
  - Cups are NOT categories (e.g. Statements/Questions) and NOT saved collections.
"""
from __future__ import annotations

import html
from typing import Dict, List, Optional

import streamlit as st

from config.languages import LANGUAGES, Language, get_language, language_name
from config.settings import get_settings
from services.grammar_service import (
    GRAMMAR_COLORS,
    ROLE_EXPLANATIONS,
    grammar_legend,
    render_annotated_html,
)
from services.romanization_service import romanize, should_romanize
from services.translation_service import get_translation_service

# Default workspace starts with at least THREE language Cups side by side
DEFAULT_INITIAL_CUPS = [
    {"id": "cup_1", "language": "en"},  # Cup 1: English
    {"id": "cup_2", "language": "ja"},  # Cup 2: Japanese
    {"id": "cup_3", "language": "ko"},  # Cup 3: Korean
]

WORKSPACE_CSS = """
<style>
    /* Full-width responsive layout for comfortable side-by-side editing */
    .block-container {
        max-width: 98% !important;
        padding-top: 1rem !important;
        padding-bottom: 2.5rem !important;
    }
    
    /* Workspace header */
    .wc-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 0.85rem;
        padding-bottom: 0.65rem;
        border-bottom: 1px solid #e2e8f0;
    }
    .wc-title {
        font-size: 1.7rem;
        font-weight: 800;
        color: #0f172a;
        display: flex;
        align-items: center;
        gap: 0.5rem;
        letter-spacing: -0.02em;
    }
    .wc-subtitle {
        color: #475569;
        font-size: 0.95rem;
        margin-top: 0.2rem;
    }

    /* Cup Card Container (Cup-like aesthetic with ceramic rim accent) */
    .wc-cup-container {
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-top: 5px solid #2563eb;
        border-radius: 12px;
        padding: 1rem;
        margin-bottom: 1rem;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
        display: flex;
        flex-direction: column;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    .wc-cup-container:hover {
        box-shadow: 0 6px 20px rgba(15, 23, 42, 0.09);
    }
    
    /* Cup Header */
    .wc-cup-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 0.6rem;
    }
    .wc-cup-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        color: #1e293b;
        font-weight: 700;
        font-size: 0.95rem;
        padding: 0.25rem 0.7rem;
        border-radius: 8px;
    }

    /* Cup textarea typography */
    .stTextArea textarea {
        font-size: 1.02rem !important;
        line-height: 1.6 !important;
        border-radius: 8px !important;
        border: 1px solid #cbd5e1 !important;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif !important;
    }
    .stTextArea textarea:focus {
        border-color: #2563eb !important;
        box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.2) !important;
    }

    /* Meta text counter */
    .wc-meta-bar {
        display: flex;
        justify-content: flex-end;
        font-size: 0.78rem;
        color: #94a3b8;
        margin-top: -0.35rem;
        margin-bottom: 0.4rem;
    }

    /* Grammar Highlighting Box (Grammarly inspired inline view) */
    .wc-grammar-box {
        min-height: 5.5rem;
        margin-top: 0.4rem;
        margin-bottom: 0.5rem;
        padding: 0.75rem 0.85rem;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        background-color: #f8fafc;
        line-height: 1.7;
        font-size: 0.96rem;
        color: #0f172a;
        white-space: pre-wrap;
        word-break: break-word;
    }
    .wc-grammar-empty {
        color: #94a3b8;
        font-style: italic;
        font-size: 0.88rem;
    }
    .wc-section-label {
        font-size: 0.8rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #475569;
        margin-top: 0.6rem;
        margin-bottom: 0.25rem;
        display: flex;
        align-items: center;
        gap: 0.35rem;
    }

    /* Romanization Box (Pronunciation) */
    .wc-romanization-box {
        background: #fdfefe;
        border: 1px dashed #cbd5e1;
        border-radius: 7px;
        padding: 0.4rem 0.65rem;
        margin-top: 0.45rem;
        font-size: 0.86rem;
        color: #334155;
        line-height: 1.5;
    }

    /* Legend Bar */
    .wc-legend-bar {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 0.75rem 1.1rem;
        margin-top: 1.5rem;
        margin-bottom: 1rem;
        box-shadow: 0 1px 4px rgba(0, 0, 0, 0.03);
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.9rem;
    }
    .wc-legend-title {
        font-weight: 750;
        font-size: 0.88rem;
        color: #1e293b;
        margin-right: 0.35rem;
    }
    .wc-legend-chip {
        display: inline-flex;
        align-items: center;
        gap: 0.3rem;
        font-size: 0.84rem;
        font-weight: 650;
        padding: 3px 8px;
        border-radius: 5px;
        cursor: default;
    }
</style>
"""


def _initialize_state() -> None:
    """Initialize the Cups workspace state in this browser session."""
    if "cups" not in st.session_state:
        st.session_state["cups"] = [dict(c) for c in DEFAULT_INITIAL_CUPS]

    # Ensure each cup has its text and status fields initialized
    for cup in st.session_state["cups"]:
        cup_id = cup["id"]
        st.session_state.setdefault(f"text_{cup_id}", "")
        st.session_state.setdefault(f"status_{cup_id}", "")
        st.session_state.setdefault(f"select_lang_{cup_id}", cup["language"])

    st.session_state.setdefault("last_source_cup", None)
    st.session_state.setdefault("workspace_message", "")


def _get_available_languages(current_cup_id: str) -> List[str]:
    """
    Return language codes available for a Cup.
    Avoids duplicate language selections by excluding languages already assigned
    to other cups, while keeping the current cup's selected language.
    """
    all_codes = [lang.code for lang in LANGUAGES]
    assigned_other = {
        cup["language"]
        for cup in st.session_state["cups"]
        if cup["id"] != current_cup_id
    }
    return [c for c in all_codes if c not in assigned_other]


def _on_lang_changed(cup_id: str) -> None:
    """Callback when a Cup's language selector changes."""
    new_lang = st.session_state.get(f"select_lang_{cup_id}")
    if new_lang:
        for c in st.session_state["cups"]:
            if c["id"] == cup_id:
                c["language"] = new_lang
                break


def _add_cup() -> None:
    """Add a new Cup to the workspace with the first unused language."""
    cups = st.session_state["cups"]
    used_languages = {c["language"] for c in cups}
    all_codes = [lang.code for lang in LANGUAGES]

    # Pick next available language not currently in use
    next_lang = next((c for c in all_codes if c not in used_languages), all_codes[0])

    # Generate unique ID
    num = len(cups) + 1
    new_id = f"cup_{num}"
    while any(c["id"] == new_id for c in cups):
        num += 1
        new_id = f"cup_{num}"

    cups.append({"id": new_id, "language": next_lang})
    st.session_state[f"text_{new_id}"] = ""
    st.session_state[f"status_{new_id}"] = ""
    st.session_state[f"select_lang_{new_id}"] = next_lang
    st.session_state["workspace_message"] = f"Added Cup {num} ({language_name(next_lang)})."


def _remove_cup(cup_id: str) -> None:
    """Remove a Cup from the workspace."""
    cups = st.session_state["cups"]
    if len(cups) <= 1:
        st.session_state["workspace_message"] = "Cannot remove the only Cup."
        return
    st.session_state["cups"] = [c for c in cups if c["id"] != cup_id]
    st.session_state.pop(f"text_{cup_id}", None)
    st.session_state.pop(f"status_{cup_id}", None)
    st.session_state.pop(f"select_lang_{cup_id}", None)
    st.session_state["workspace_message"] = ""


def _translate_from_cup(source_cup_id: str) -> None:
    """
    Translate text from the source Cup into all other Cups in the workspace.
    Source text remains completely intact.
    Uses Aiki translation service. If Aiki is not configured, displays an honest notice
    and does not invent fake translations.
    """
    cups = st.session_state["cups"]
    source_cup = next((c for c in cups if c["id"] == source_cup_id), None)
    if not source_cup:
        return

    source_text = st.session_state.get(f"text_{source_cup_id}", "").strip()
    source_lang = source_cup["language"]

    if not source_text:
        st.session_state[f"status_{source_cup_id}"] = "Write text in this Cup first to translate."
        return

    st.session_state[f"status_{source_cup_id}"] = ""
    service = get_translation_service()

    target_cups = [c for c in cups if c["id"] != source_cup_id]
    translation_succeeded = False

    for target_cup in target_cups:
        target_id = target_cup["id"]
        target_lang = target_cup["language"]

        result = service.translate(source_text, source_lang, target_lang)
        if result.ok:
            st.session_state[f"text_{target_id}"] = result.translated_text
            st.session_state[f"status_{target_id}"] = ""
            translation_succeeded = True
        else:
            st.session_state[f"status_{target_id}"] = result.message

    st.session_state["last_source_cup"] = source_cup_id

    if not service.is_connected:
        st.session_state["workspace_message"] = (
            f"Translate triggered from {language_name(source_lang)} Cup. "
            "Aiki translation provider is not configured. Existing Cup contents were preserved; no simulated translations were produced."
        )
    elif translation_succeeded:
        st.session_state["workspace_message"] = (
            f"Successfully translated from {language_name(source_lang)} into other Cups."
        )


def _render_cup(cup: dict, index: int, total_cups: int) -> None:
    """Render a single Cup language window."""
    cup_id = cup["id"]
    current_lang = cup["language"]

    # Cup Header Bar: Badge, Language Dropdown, and Remove Button
    col_badge, col_lang, col_remove = st.columns([2.5, 5, 2.5], vertical_alignment="center")
    with col_badge:
        st.markdown(
            f'<div class="wc-cup-badge">☕ Cup {index + 1}</div>',
            unsafe_allow_html=True,
        )
    with col_lang:
        available_languages = _get_available_languages(cup_id)
        if current_lang not in available_languages:
            available_languages.insert(0, current_lang)

        st.selectbox(
            "Language",
            options=available_languages,
            index=available_languages.index(current_lang) if current_lang in available_languages else 0,
            format_func=language_name,
            key=f"select_lang_{cup_id}",
            on_change=_on_lang_changed,
            args=(cup_id,),
            label_visibility="collapsed",
        )
    with col_remove:
        if total_cups > 1:
            st.button(
                "✕ Remove",
                key=f"remove_{cup_id}",
                on_click=_remove_cup,
                args=(cup_id,),
                use_container_width=True,
                help="Remove this Cup from the workspace",
            )

    # Editable Text Area for this Cup
    settings = get_settings()
    st.text_area(
        label=f"{language_name(current_lang)} Text",
        key=f"text_{cup_id}",
        height=190,
        max_chars=settings.max_input_chars,
        placeholder=f"Write or paste {language_name(current_lang)} text here…",
        label_visibility="collapsed",
    )

    # Word and Character Counter
    raw_text = st.session_state.get(f"text_{cup_id}", "")
    word_count = len(raw_text.split()) if raw_text else 0
    char_count = len(raw_text)
    st.markdown(
        f'<div class="wc-meta-bar">{word_count} words · {char_count} chars</div>',
        unsafe_allow_html=True,
    )

    # Prominent Primary Action: Translate from THIS Cup into the other Cups
    other_cups_count = total_cups - 1
    st.button(
        f"Translate to other Cups ({other_cups_count}) ➔",
        key=f"translate_{cup_id}",
        type="primary",
        on_click=_translate_from_cup,
        args=(cup_id,),
        use_container_width=True,
        help=f"Translate this {language_name(current_lang)} text into all other language Cups",
    )

    # Inline Grammatical Highlighting (Grammarly-inspired)
    trimmed_text = raw_text.strip()
    st.markdown(
        '<div class="wc-section-label">🔍 Sentence Structure (Inline Highlighting)</div>',
        unsafe_allow_html=True,
    )
    if trimmed_text:
        annotated = render_annotated_html(trimmed_text, current_lang)
        st.markdown(f'<div class="wc-grammar-box">{annotated}</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            '<div class="wc-grammar-box wc-grammar-empty">Type in this Cup or translate from another Cup to see grammatical components.</div>',
            unsafe_allow_html=True,
        )

    # Romanization section (Pronunciation guide for non-Latin script languages)
    if should_romanize(current_lang) and trimmed_text:
        res = romanize(trimmed_text, current_lang)
        if res.ok:
            st.markdown(
                f'<div class="wc-romanization-box"><b>{html.escape(res.scheme or "Pronunciation")}:</b> {html.escape(res.text)}</div>',
                unsafe_allow_html=True,
            )
        elif res.message:
            st.caption(f"Pronunciation: {res.message}")

    # Cup status / notice message
    status = st.session_state.get(f"status_{cup_id}", "")
    if status:
        st.caption(f"Status: {status}")


def render_translator() -> None:
    """Render the WordCups multilingual writing workspace."""
    _initialize_state()
    st.markdown(WORKSPACE_CSS, unsafe_allow_html=True)

    # Workspace Top Bar
    header_left, header_right = st.columns([3.5, 1.5], vertical_alignment="center")
    with header_left:
        st.markdown(
            '<div class="wc-title">☕ WordCups</div>'
            '<div class="wc-subtitle">Multilingual Writing & Translation Workspace — Work with the same text across multiple languages simultaneously.</div>',
            unsafe_allow_html=True,
        )
    with header_right:
        st.button(
            "+ Add Cup",
            key="add_cup_top",
            type="secondary",
            on_click=_add_cup,
            use_container_width=True,
            help="Add another language Cup window to the workspace",
        )

    # Workspace status notification message
    msg = st.session_state.get("workspace_message", "")
    if msg:
        st.info(msg)

    cups = st.session_state["cups"]
    num_cups = len(cups)

    # Display Cups side by side
    # For up to 4 cups: 1 row with equal-width columns.
    # For 5+ cups: clean rows of 3 columns so text editing remains spacious and comfortable.
    chunk_size = 4 if num_cups == 4 else 3
    for row_start in range(0, num_cups, chunk_size):
        row_cups = cups[row_start : row_start + chunk_size]
        cols = st.columns(len(row_cups), gap="medium")
        for i, (cup, col) in enumerate(zip(row_cups, cols)):
            with col:
                _render_cup(cup, row_start + i, num_cups)

    # Bottom Actions Bar
    b_col1, b_col2, b_spacer = st.columns([2, 2, 6], vertical_alignment="center")
    with b_col1:
        st.button(
            "+ Add Cup",
            key="add_cup_bottom",
            on_click=_add_cup,
            help="Add another language Cup window",
        )
    with b_col2:
        if st.button("Clear All Cups", help="Clear text across all Cups in the workspace"):
            for c in cups:
                st.session_state[f"text_{c['id']}"] = ""
                st.session_state[f"status_{c['id']}"] = ""
            st.session_state["workspace_message"] = "All Cups cleared."
            st.rerun()

    # Grammar Color Legend (Grammarly-inspired inline reference)
    legend_items = []
    for role, text_col, bg_col, expl in grammar_legend():
        item_html = (
            f'<span class="wc-legend-chip" title="{html.escape(expl)}" '
            f'style="color:{text_col};background-color:{bg_col};border-bottom:2px solid {text_col};">'
            f'{html.escape(role)}'
            f'</span>'
        )
        legend_items.append(item_html)

    legend_bar_html = (
        '<div class="wc-legend-bar">'
        '<span class="wc-legend-title">Grammar Legend:</span>'
        + " ".join(legend_items) +
        '<span style="color:#94a3b8;font-size:0.8rem;margin-left:auto;">(Experimental structural preview)</span>'
        '</div>'
    )
    st.markdown(legend_bar_html, unsafe_allow_html=True)

    # Translation provider status notice (Requirement 5)
    service = get_translation_service()
    if not service.is_connected:
        st.caption(
            "ℹ️ Translation Integration (Aiki): Not configured. Workspace text is fully editable across all language Cups. "
            "Translation connects automatically once Aiki credentials and API endpoints are provided."
        )
