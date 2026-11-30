"""
Verbridge Multilingual Writing & Translation Workspace.

Core Concept:
  - Cups are language-specific writing windows displayed side by side.
  - Users write in one language Cup and translate content into the other Cups.
  - Users can edit any Cup directly and use it as the source for translation.
  - Grammar roles are highlighted inside each Cup's text box, the romanized reading
    under non-Latin Cups uses the same colors, and slang is underlined and explained.
    Analysis comes from Aiki (services/grammar_service.py).
  - Cups are NOT categories (e.g. Statements/Questions) and NOT saved collections.
"""
from __future__ import annotations

import html
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional

import streamlit as st

from config.languages import LANGUAGES, Language, get_language, language_name
from config.settings import get_settings
from components.cup_editor import cup_editor
from components.speech import speech_locale
from database import library_store
from services.grammar_service import (
    GRAMMAR_BG_COLORS,
    GRAMMAR_COLORS,
    SLANG_COLOR,
    Analysis,
    analyze_many,
    grammar_legend,
    analysis_in_flight,
    plain_punctuation,
)
from services.romanization_service import romanization_scheme, romanize, should_romanize
from services.translation_service import TONE_NATURAL, TONES, get_translation_service
from services.word_choice_service import suggest_word_choices

# Default workspace starts with at least THREE language Cups side by side
# CONFIGURATION: How often (seconds) the page checks whether background analysis finished.
ANALYSIS_POLL_SECONDS = 0.8

# CONFIGURATION: Height of each Cup's text box, in pixels.
EDITOR_HEIGHT = 190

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
        padding-top: 3.2rem !important;   /* clear Streamlit's top bar so the tabs stay visible */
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
        white-space: nowrap;
    }
    .wc-cup-source {
        background: #eff6ff;
        border-color: #93c5fd;
        color: #1d4ed8;
    }

    /* The single Translate button: large and prominent */
    .st-key-translate { margin-top: 0.6rem; }
    .st-key-translate button {
        min-height: 3.2rem;
        font-size: 1.08rem !important;
        font-weight: 700;
        border-radius: 10px;
    }
    .st-key-translate button p { font-size: 1.08rem; font-weight: 700; }

    /* Meta text counter */
    .wc-meta-bar {
        display: flex;
        justify-content: flex-end;
        font-size: 0.78rem;
        color: #94a3b8;
        margin-top: -0.6rem;
        margin-bottom: 0.4rem;
    }

    /* Romanized reading under non-Latin Cups, colored by grammar role */
    .wc-reading {
        background: #fdfefe;
        border: 1px dashed #cbd5e1;
        border-radius: 7px;
        padding: 0.45rem 0.7rem;
        margin-top: 0.45rem;
        font-size: 0.92rem;
        color: #334155;
        line-height: 1.9;
    }
    .wc-reading-pending {
        color: #94a3b8;
        font-style: italic;
        font-size: 0.86rem;
    }
    .wc-reading-label {
        display: block;
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #64748b;
        line-height: 1.4;
        margin-bottom: 0.1rem;
    }
    .wc-reading-seg {
        border-radius: 3px;
        padding: 0 2px;
        cursor: default;
    }
    .wc-slang-mark {
        text-decoration: underline wavy;
        text-underline-offset: 4px;
        text-decoration-thickness: 1.5px;
    }

    /* Slang & colloquialisms list */
    .wc-slang-box {
        margin-top: 0.45rem;
        padding: 0.45rem 0.7rem;
        border-left: 3px solid #db2777;
        background: rgba(219, 39, 119, 0.05);
        border-radius: 0 7px 7px 0;
        font-size: 0.86rem;
        color: #334155;
        line-height: 1.55;
    }
    .wc-slang-box b { color: #9d174d; }

    /* Legend Bar */
    .wc-legend-bar {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 0.75rem 1.1rem;
        margin-top: 0.2rem;
        margin-bottom: 0.9rem;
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
        st.session_state.setdefault(f"version_{cup_id}", 0)
        st.session_state.setdefault(f"status_{cup_id}", "")
        st.session_state.setdefault(f"select_lang_{cup_id}", cup["language"])

    st.session_state.setdefault("last_source_cup", None)
    st.session_state.setdefault("active_cup", None)   # Cup the learner edited last: the translate source
    st.session_state.setdefault("workspace_message", "")


def _set_cup_text(cup_id: str, text: str) -> None:
    """Replace a Cup's text from Python. Bumping the version makes the editor adopt it."""
    st.session_state[f"text_{cup_id}"] = text
    version = max(st.session_state.get(f"version_{cup_id}", 0), st.session_state.get(f"_version_seed_{cup_id}", 0)) + 1
    st.session_state[f"version_{cup_id}"] = version
    st.session_state[f"_version_seed_{cup_id}"] = version


def _sync_from_editor(cup_id: str) -> None:
    """Apply the learner's latest edit, ignoring values sent before Python replaced the text."""
    value = st.session_state.get(f"editor_{cup_id}")
    if (
        isinstance(value, dict)
        and value.get("version") == st.session_state.get(f"version_{cup_id}")
        and isinstance(value.get("text"), str)
    ):
        text = value["text"][: get_settings().max_input_chars]
        if text != st.session_state.get(f"text_{cup_id}"):
            st.session_state["active_cup"] = cup_id
        st.session_state[f"text_{cup_id}"] = text


def _source_cup_id() -> str:
    """The Cup to translate from: the one edited last, else the first Cup with text."""
    cups = st.session_state["cups"]
    active = st.session_state.get("active_cup")
    if any(c["id"] == active for c in cups):
        return active
    with_text = [c["id"] for c in cups if st.session_state.get(f"text_{c['id']}", "").strip()]
    return with_text[0] if with_text else cups[0]["id"]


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
    _set_cup_text(new_id, "")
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
    st.session_state.pop(f"version_{cup_id}", None)
    st.session_state.pop(f"status_{cup_id}", None)
    st.session_state.pop(f"select_lang_{cup_id}", None)
    st.session_state["workspace_message"] = ""


def _translate_from_active_cup() -> None:
    """Translate button callback. The source is decided now, after the latest edits are applied,
    so typing in a Cup and clicking straight away translates from that Cup."""
    for cup in st.session_state["cups"]:
        _sync_from_editor(cup["id"])
    _translate_from_cup(_source_cup_id())


def _clear_all_cups() -> None:
    for cup in st.session_state["cups"]:
        _set_cup_text(cup["id"], "")
        st.session_state[f"status_{cup['id']}"] = ""
    st.session_state["active_cup"] = None
    st.session_state["workspace_message"] = "All Cups cleared."


def _translate_from_cup(source_cup_id: str) -> None:
    """
    Translate text from the source Cup into all other Cups in the workspace.
    Source text remains completely intact.
    Uses the Aiki translation service. If Aiki is not configured or a request fails,
    shows an honest notice and does not invent translations.
    """
    cups = st.session_state["cups"]
    source_cup = next((c for c in cups if c["id"] == source_cup_id), None)
    if not source_cup:
        return

    _sync_from_editor(source_cup_id)
    source_text = st.session_state.get(f"text_{source_cup_id}", "").strip()
    source_lang = source_cup["language"]

    if not source_text:
        st.session_state[f"status_{source_cup_id}"] = "Write text in this Cup first to translate."
        return

    st.session_state[f"status_{source_cup_id}"] = ""
    service = get_translation_service()

    target_cups = [c for c in cups if c["id"] != source_cup_id]
    translation_succeeded = False

    # All target Cups are translated at the same time; state is written afterwards.
    with ThreadPoolExecutor(max_workers=max(1, len(target_cups))) as pool:
        tone = st.session_state.get("tone") or TONE_NATURAL
        results = list(pool.map(
            lambda cup: service.translate(source_text, source_lang, cup["language"], tone), target_cups
        ))

    for target_cup, result in zip(target_cups, results):
        target_id = target_cup["id"]
        if result.ok:
            _set_cup_text(target_id, result.translated_text)
            st.session_state[f"status_{target_id}"] = ""
            translation_succeeded = True
        else:
            st.session_state[f"status_{target_id}"] = result.message

    st.session_state["last_source_cup"] = source_cup_id
    st.session_state["active_cup"] = source_cup_id

    if translation_succeeded:
        try:
            library_store.add_history(source_lang, _cup_entries(), tone)
        except Exception:
            pass  # history is a convenience; a storage problem must not hide the translation

    if not service.is_connected:
        st.session_state["workspace_message"] = (
            f"Translate triggered from {language_name(source_lang)} Cup. "
            "Aiki translation provider is not configured. Existing Cup contents were preserved; no simulated translations were produced."
        )
    elif translation_succeeded:
        st.session_state["workspace_message"] = (
            f"Successfully translated from {language_name(source_lang)} into other Cups."
        )
    else:
        st.session_state["workspace_message"] = (
            f"Translation from {language_name(source_lang)} Cup failed. Existing Cup contents were preserved; "
            "see the notice under each Cup."
        )


def _render_cup(cup: dict, index: int, total_cups: int, analysis: Optional[Analysis], is_source: bool) -> None:
    """Render a single Cup language window."""
    cup_id = cup["id"]
    current_lang = cup["language"]

    # Cup Header Bar: Badge, Language Dropdown, and Remove Button
    col_badge, col_lang, col_remove = st.columns([2.4, 5.6, 1.1], vertical_alignment="center", gap="small")
    with col_badge:
        st.markdown(
            f'<div class="wc-cup-badge{" wc-cup-source" if is_source else ""}" '
            f'title="{"Source: the Translate button translates from this Cup" if is_source else ""}">'
            f'{"✍️" if is_source else "☕"} Cup {index + 1}</div>',
            unsafe_allow_html=True,
        )
    with col_lang:
        available_languages = _get_available_languages(cup_id)
        if current_lang not in available_languages:
            available_languages.insert(0, current_lang)

        st.selectbox(
            "Language",
            options=available_languages,
            format_func=language_name,
            key=f"select_lang_{cup_id}",
            on_change=_on_lang_changed,
            args=(cup_id,),
            label_visibility="collapsed",
        )
    with col_remove:
        if total_cups > 1:
            st.button(
                "✕",
                key=f"remove_{cup_id}",
                on_click=_remove_cup,
                args=(cup_id,),
                width="stretch",
                help="Remove this Cup from the workspace",
            )

    # Editable text box with grammar highlighting drawn inside it
    settings = get_settings()
    raw_text = st.session_state.get(f"text_{cup_id}", "")
    cup_editor(
        text=raw_text,
        version=st.session_state.get(f"version_{cup_id}", 0),
        pieces=_editor_pieces(analysis),
        annotated_text=analysis.text if analysis else None,
        placeholder=f"Write or paste {language_name(current_lang)} text here…",
        max_chars=settings.max_input_chars,
        height=EDITOR_HEIGHT,
        key=f"editor_{cup_id}",
        speech_lang=speech_locale(current_lang),
    )

    # Word and Character Counter
    char_count = len(raw_text)
    if current_lang in ("ja", "zh-CN", "zh-TW"):
        counter = f"{char_count} chars"  # written without spaces, so a word count is meaningless
    else:
        counter = f"{len(raw_text.split())} words · {char_count} chars"
    choices_col, counter_col = st.columns([1.3, 1], vertical_alignment="center")
    with counter_col:
        st.markdown(f'<div class="wc-meta-bar">{counter}</div>', unsafe_allow_html=True)
    with choices_col:
        if raw_text.strip():
            with st.popover("🔁 Word choices", width="stretch"):
                _render_word_choices(cup_id, current_lang, raw_text)

    trimmed_text = raw_text.strip()

    # Romanized reading (pronunciation guide) for non-Latin scripts, colored by role
    if should_romanize(current_lang) and trimmed_text:
        if analysis and analysis.pending:
            st.markdown(
                '<div class="wc-reading wc-reading-pending">Reading the text with Aiki…</div>',
                unsafe_allow_html=True,
            )
        elif analysis and analysis.has_readings:
            st.markdown(_reading_html(analysis, current_lang), unsafe_allow_html=True)
        else:
            # Aiki's analysis failed here, so use the offline library instead of waiting on Aiki again.
            res = romanize(trimmed_text, current_lang, use_aiki=False)
            if res.ok:
                st.markdown(
                    f'<div class="wc-reading"><span class="wc-reading-label">{html.escape(res.scheme or "Pronunciation")}</span>'
                    f'{html.escape(res.text)}</div>',
                    unsafe_allow_html=True,
                )
            elif res.message:
                st.caption(f"Pronunciation: {res.message}")

    # Slang and colloquialisms found in this Cup
    if analysis and analysis.slang:
        items = "<br>".join(
            f"<b>{html.escape(seg.text.strip())}</b>"
            + (f" <i>({html.escape(seg.reading)})</i>" if seg.reading else "")
            + f" — {html.escape(seg.note)}"
            for seg in analysis.slang
        )
        st.markdown(f'<div class="wc-slang-box">💬 <b>Slang &amp; colloquial</b><br>{items}</div>', unsafe_allow_html=True)

    # Where the highlighting came from, when it is not the full Aiki analysis
    if analysis and not analysis.pending and analysis.source in ("basic", "mixed"):
        reason = f" Aiki: {analysis.error}" if analysis.error else " Aiki is not configured."
        st.caption(
            ("Highlighting uses the basic offline word list, which misses most words." if analysis.source == "basic"
             else "Some sentences use the basic offline word list.") + reason
        )

    # Cup status / notice message
    status = st.session_state.get(f"status_{cup_id}", "")
    if status:
        st.caption(f"Status: {status}")


def _fetch_word_choices(cup_id: str, language_code: str) -> None:
    text = st.session_state.get(f"text_{cup_id}", "")
    try:
        st.session_state[f"choices_{cup_id}"] = (text, suggest_word_choices(text, language_code), "")
    except Exception as error:
        st.session_state[f"choices_{cup_id}"] = (text, [], f"Aiki could not suggest word choices: {error}")


def _apply_word_choice(cup_id: str, word: str, replacement: str) -> None:
    text = st.session_state.get(f"text_{cup_id}", "")
    if word in text:
        _set_cup_text(cup_id, text.replace(word, replacement, 1))
        st.session_state["workspace_message"] = f"Swapped “{word}” for “{replacement}”."


def _render_word_choices(cup_id: str, language_code: str, text: str) -> None:
    """Alternatives for words in this Cup (e.g. あなた → 君 / お前); click one to swap it in."""
    stored = st.session_state.get(f"choices_{cup_id}")
    if not stored or stored[0] != text:
        st.caption("Find words you could swap for a different nuance or politeness level, "
                   "like あなた → 君 (kimi) or お前 (omae).")
        st.button("Suggest word choices", key=f"choices_btn_{cup_id}", type="primary",
                  on_click=_fetch_word_choices, args=(cup_id, language_code), width="stretch")
        return
    _text, choices, error = stored
    if error:
        st.caption(error)
        return
    if not choices:
        st.caption("Aiki found no words with useful alternatives here.")
        return
    for c_index, choice in enumerate(choices):
        st.markdown(f"**{html.escape(choice.word)}** — {html.escape(choice.nuance)}" if choice.nuance
                    else f"**{html.escape(choice.word)}**")
        for a_index, alt in enumerate(choice.alternatives):
            label = alt.text + (f"  ({alt.reading})" if alt.reading else "")
            st.button(
                label,
                key=f"alt_{cup_id}_{c_index}_{a_index}",
                help=alt.nuance or None,
                on_click=_apply_word_choice,
                args=(cup_id, choice.word, alt.text),
                width="stretch",
            )
            if alt.nuance:
                st.caption(alt.nuance)


def _cup_entries() -> List[tuple]:
    """Every Cup's (language, text) in workspace order, skipping empty Cups."""
    return [
        (cup["language"], st.session_state.get(f"text_{cup['id']}", "").strip())
        for cup in st.session_state["cups"]
        if st.session_state.get(f"text_{cup['id']}", "").strip()
    ]


def _looks_like_phrase(text: str, language_code: str) -> bool:
    """Short text without sentence-ending punctuation is saved as a phrase."""
    if any(mark in text for mark in ".!?。！？"):
        return False
    if language_code in ("ja", "zh-CN", "zh-TW"):
        return len(text) <= 12
    return len(text.split()) <= 5


def _save_current() -> None:
    for cup in st.session_state["cups"]:
        _sync_from_editor(cup["id"])
    entries = _cup_entries()
    if not entries:
        st.session_state["workspace_message"] = "Write something in a Cup first, then save it."
        return
    source_id = _source_cup_id()
    source_lang = next(c["language"] for c in st.session_state["cups"] if c["id"] == source_id)
    source_text = st.session_state.get(f"text_{source_id}", "").strip() or entries[0][1]
    kind = "phrase" if _looks_like_phrase(source_text, source_lang) else "sentence"
    library_store.save_item(kind, source_lang, entries, st.session_state.get("tone", TONE_NATURAL))
    st.session_state["workspace_message"] = f"Saved to your {kind}s ({len(entries)} languages)."


def load_into_cups(entries) -> None:
    """Replace the workspace with these (language, text) pairs, one Cup each."""
    for cup in st.session_state.get("cups", []):
        for prefix in ("text_", "status_", "select_lang_", "choices_"):
            st.session_state.pop(f"{prefix}{cup['id']}", None)
    cups = []
    for index, (lang, text) in enumerate(entries):
        cup_id = f"cup_{index + 1}"
        cups.append({"id": cup_id, "language": lang})
        st.session_state[f"select_lang_{cup_id}"] = lang
        st.session_state[f"status_{cup_id}"] = ""
        _set_cup_text(cup_id, text)   # new version, so each editor adopts the loaded text
    st.session_state["cups"] = cups
    st.session_state["active_cup"] = cups[0]["id"] if cups else None
    st.session_state["workspace_message"] = "Loaded into the Cups."


def _collect_slang(analyses_by_cup: Dict[str, Analysis]) -> None:
    """Add every slang phrase Aiki explained to the slang collection (once per session)."""
    seen = st.session_state.setdefault("_slang_seen", set())
    for cup in st.session_state["cups"]:
        analysis = analyses_by_cup.get(cup["id"])
        if not analysis or analysis.pending or analysis.source not in ("aiki", "mixed"):
            continue
        for seg in analysis.slang:
            key = (cup["language"], seg.text.strip())
            if key in seen:
                continue
            seen.add(key)
            try:
                library_store.add_slang(cup["language"], seg.text, seg.reading, seg.note, analysis.text[:240])
            except Exception:
                pass  # the collection is a convenience; never break the workspace over it


def _editor_pieces(analysis: Optional[Analysis]) -> List[Dict]:
    """Turn an analysis into the colored pieces the editor draws behind the text."""
    if not analysis:
        return []
    return [
        {
            "t": seg.text,
            "bg": GRAMMAR_BG_COLORS[seg.role] if seg.role else "",
            "line": GRAMMAR_COLORS[seg.role] if seg.role else "",
            "slang": bool(seg.note),
        }
        for seg in analysis.segments
    ]


def _reading_html(analysis: Analysis, language_code: str) -> str:
    """Romanized reading with each phrase colored like its grammar role; hover shows details."""
    parts: List[str] = []
    for seg in analysis.segments:
        if seg.reading:
            if parts and not parts[-1].endswith(("<br>", "(", '"')):
                parts.append(" ")
            title = " · ".join(x for x in (seg.role, seg.text.strip(), seg.note) if x)
            style = ""
            classes = "wc-reading-seg"
            if seg.role:
                style = f"color:{GRAMMAR_COLORS[seg.role]};background:{GRAMMAR_BG_COLORS[seg.role]};"
            if seg.note:
                classes += " wc-slang-mark"
                style += f"text-decoration-color:{SLANG_COLOR};"
            parts.append(f'<span class="{classes}" style="{style}" title="{html.escape(title)}">{html.escape(seg.reading)}</span>')
        else:
            gap = seg.text
            if "\n" in gap:
                parts.append("<br>" * min(gap.count("\n"), 2))
            punct = plain_punctuation(gap.strip())
            if punct:
                parts.append(html.escape(punct))
    label = html.escape(romanization_scheme(language_code) or "Pronunciation")
    return f'<div class="wc-reading"><span class="wc-reading-label">{label} · Aiki</span>{"".join(parts)}</div>'


def render_translator() -> None:
    """Render the Verbridge multilingual writing workspace."""
    _initialize_state()
    st.markdown(WORKSPACE_CSS, unsafe_allow_html=True)

    # Workspace Top Bar
    st.markdown(
        '<div class="wc-title">☕ Verbridge</div>'
        '<div class="wc-subtitle">Multilingual Writing & Translation Workspace — Work with the same text across multiple languages simultaneously.</div>',
        unsafe_allow_html=True,
    )

    # Workspace status notification message
    msg = st.session_state.get("workspace_message", "")
    if msg:
        st.info(msg)

    cups = st.session_state["cups"]
    num_cups = len(cups)

    # Pick up edits from each Cup's editor, then analyze all Cups (cached per sentence).
    # Uncached sentences are analyzed in the background so the Cups appear immediately;
    # the page redraws with highlights when they finish (see the end of this function).
    for cup in cups:
        _sync_from_editor(cup["id"])
    texts = [(st.session_state.get(f"text_{cup['id']}", ""), cup["language"]) for cup in cups]
    analyses = analyze_many([(t, lang) for t, lang in texts if t.strip()], wait_for_results=False)
    analysis_by_cup: Dict[str, Analysis] = {}
    remaining = iter(analyses)
    for cup, (t, _lang) in zip(cups, texts):
        if t.strip():
            analysis_by_cup[cup["id"]] = next(remaining)

    analysis_pending = any(a.pending for a in analyses)
    _collect_slang(analysis_by_cup)

    # Grammar Color Legend, shown above the Cups it explains
    legend_items = []
    for role, text_col, bg_col, expl in grammar_legend():
        legend_items.append(
            f'<span class="wc-legend-chip" title="{html.escape(expl)}" '
            f'style="color:{text_col};background-color:{bg_col};border-bottom:2px solid {text_col};">'
            f'{html.escape(role)}</span>'
        )
    legend_items.append(
        f'<span class="wc-legend-chip" title="Slang, colloquialisms and casual speech, explained under the Cup" '
        f'style="color:{SLANG_COLOR};text-decoration:underline wavy {SLANG_COLOR};text-underline-offset:4px;">'
        f'Slang / colloquial</span>'
    )
    st.markdown(
        '<div class="wc-legend-bar"><span class="wc-legend-title">Highlighting:</span>'
        + " ".join(legend_items)
        + (
            '<span style="color:#2563eb;font-size:0.8rem;margin-left:auto;">⏳ Aiki is analyzing grammar…</span></div>'
            if analysis_pending
            else '<span style="color:#94a3b8;font-size:0.8rem;margin-left:auto;">Hover the reading line for details</span></div>'
        ),
        unsafe_allow_html=True,
    )

    # Add Cup sits just above the Cups
    add_col, _add_spacer = st.columns([1.2, 8.8])
    with add_col:
        st.button(
            "+ Add Cup",
            key="add_cup",
            on_click=_add_cup,
            width="stretch",
            help="Add another language Cup window to the workspace",
        )

    source_id = _source_cup_id()

    # Display Cups side by side
    # For up to 4 cups: 1 row with equal-width columns.
    # For 5+ cups: clean rows of 3 columns so text editing remains spacious and comfortable.
    chunk_size = 4 if num_cups == 4 else 3
    for row_start in range(0, num_cups, chunk_size):
        row_cups = cups[row_start : row_start + chunk_size]
        cols = st.columns(len(row_cups), gap="medium")
        for i, (cup, col) in enumerate(zip(row_cups, cols)):
            with col:
                _render_cup(cup, row_start + i, num_cups, analysis_by_cup.get(cup["id"]), cup["id"] == source_id)

    # Tone for the translation, then one Translate button, then Clear All and Save
    tone_labels = {key: label for key, label, _instruction in TONES}
    # The chosen tone lives in "tone"; the widget's own key is cleared by Streamlit
    # while another page is open, so it is re-seeded from "tone" each time.
    st.session_state.setdefault("tone", TONE_NATURAL)
    st.session_state["tone_widget"] = st.session_state["tone"]
    st.segmented_control(
        "Tone",
        options=list(tone_labels),
        format_func=tone_labels.get,
        key="tone_widget",
        on_change=lambda: st.session_state.update(tone=st.session_state.get("tone_widget") or TONE_NATURAL),
        help="How casual or polite the translations should be. “Match source” keeps the original's tone and slang.",
    )
    source_cup = next(c for c in cups if c["id"] == source_id)
    targets = ", ".join(language_name(c["language"]) for c in cups if c["id"] != source_id)
    st.button(
        f"Translate {language_name(source_cup['language'])} ➔ {targets}" if targets else "Translate",
        key="translate",
        type="primary",
        on_click=_translate_from_active_cup,
        width="stretch",
        disabled=num_cups < 2,
        help="Translates from the Cup you edited last (marked “source”) into every other Cup.",
    )
    clear_col, save_col, _clear_spacer = st.columns([1.6, 1.6, 6.8])
    with clear_col:
        st.button(
            "Clear All Cups",
            key="clear_all",
            on_click=_clear_all_cups,
            width="stretch",
            help="Clear text across all Cups in the workspace",
        )
    with save_col:
        st.button(
            "⭐ Save",
            key="save_cups",
            on_click=_save_current,
            width="stretch",
            help="Save every Cup's text together to Saved sentences & phrases",
        )

    # Translation provider status notice (Requirement 5)
    service = get_translation_service()
    if not service.is_connected:
        st.caption(
            "ℹ️ Translation Integration (Aiki): Not configured. Workspace text is fully editable across all language Cups. "
            "Set AIKI_ENDPOINT, AIKI_AUTH_TOKEN and AIKI_MODEL in .env and restart to enable translation."
        )

    # Redraw with highlights once the background analysis finishes. A small fragment polls
    # instead of the script waiting, so clicks and typing are never held up.
    if analysis_pending:
        _redraw_when_analyzed()


@st.fragment(run_every=ANALYSIS_POLL_SECONDS)
def _redraw_when_analyzed() -> None:
    if not analysis_in_flight():
        st.rerun(scope="app")
