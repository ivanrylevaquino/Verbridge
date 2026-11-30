"""
Library pages opened from the side navigation: saved sentences & phrases, history,
the slang collection and notes. Data lives in database/library_store.py (local SQLite).
"""
import html
from typing import Dict, List

import streamlit as st

from components.speech import listen_buttons
from components.translator import load_into_cups
from config.languages import language_name
from database import library_store
from services.translation_service import TONES

_TONE_LABELS = {key: label for key, label, _instruction in TONES}

_CARD_CSS = """
<style>
  .vb-page-title { font-size: 1.55rem; font-weight: 800; color: #0f172a; margin-bottom: 0.1rem; }
  .vb-page-sub { color: #64748b; font-size: 0.92rem; margin-bottom: 0.9rem; }
  .vb-entry { margin: 0.15rem 0 0.35rem 0; line-height: 1.55; }
  .vb-lang { display: inline-block; min-width: 5.5rem; font-size: 0.75rem; font-weight: 700;
             text-transform: uppercase; letter-spacing: 0.04em; color: #64748b; }
  .vb-text { font-size: 1.02rem; color: #0f172a; }
  .vb-meta { font-size: 0.78rem; color: #94a3b8; }
  .vb-slang-term { font-size: 1.1rem; font-weight: 700; color: #9d174d; }
  .vb-slang-reading { color: #64748b; font-style: italic; }
</style>
"""


def _header(title: str, subtitle: str) -> None:
    st.markdown(_CARD_CSS, unsafe_allow_html=True)
    st.markdown(f'<div class="vb-page-title">{html.escape(title)}</div>'
                f'<div class="vb-page-sub">{html.escape(subtitle)}</div>', unsafe_allow_html=True)


def _entries_html(entries) -> str:
    return "".join(
        f'<div class="vb-entry"><span class="vb-lang">{html.escape(language_name(lang))}</span>'
        f'<span class="vb-text">{html.escape(text)}</span></div>'
        for lang, text in entries
    )


def _open_in_cups(entries) -> None:
    load_into_cups(entries)
    st.session_state["page"] = "translate"


def _matches(item: Dict, query: str) -> bool:
    query = query.strip().lower()
    return not query or any(query in text.lower() for _lang, text in item["entries"])


# ----------------------------------------------------------------------------- saved

def _save_note(item_id: int) -> None:
    library_store.update_saved(item_id, note=st.session_state.get(f"saved_note_{item_id}", ""))


def _toggle_kind(item_id: int, kind: str) -> None:
    library_store.update_saved(item_id, kind="phrase" if kind == "sentence" else "sentence")


def render_saved_page() -> None:
    _header("📌 Saved sentences & phrases", "Everything you saved with ⭐, kept together in every language.")
    filter_col, search_col = st.columns([1, 2], vertical_alignment="bottom")
    with filter_col:
        kind = st.segmented_control(
            "Show", ["all", "sentence", "phrase"], default="all", key="saved_filter",
            format_func={"all": "All", "sentence": "Sentences", "phrase": "Phrases"}.get,
        )
    with search_col:
        query = st.text_input("Search", key="saved_search", placeholder="Search in any language…")

    items = [i for i in library_store.list_saved(None if kind in (None, "all") else kind) if _matches(i, query)]
    if not items:
        st.info("Nothing saved yet. Write or translate in the Cups, then press ⭐ Save." if not query
                else "No saved items match your search.")
        return

    for item in items:
        with st.container(border=True):
            tone = _TONE_LABELS.get(item["tone"], "")
            st.markdown(
                _entries_html(item["entries"])
                + f'<div class="vb-meta">{item["kind"].title()} · saved {html.escape(item["created_at"][:16])}'
                + (f" · tone: {html.escape(tone)}" if tone and item["tone"] != "natural" else "")
                + "</div>",
                unsafe_allow_html=True,
            )
            listen_buttons(item["entries"])
            st.text_input(
                "Note", value=item["note"], key=f"saved_note_{item['id']}",
                placeholder="Add a note (where you heard it, when to use it…)",
                on_change=_save_note, args=(item["id"],), label_visibility="collapsed",
            )
            open_col, kind_col, delete_col, _spacer = st.columns([1.3, 1.5, 1, 3])
            open_col.button("Open in Cups", key=f"saved_open_{item['id']}",
                            on_click=_open_in_cups, args=(item["entries"],), width="stretch")
            kind_col.button(f"Mark as {'phrase' if item['kind'] == 'sentence' else 'sentence'}",
                            key=f"saved_kind_{item['id']}", on_click=_toggle_kind,
                            args=(item["id"], item["kind"]), width="stretch")
            delete_col.button("Delete", key=f"saved_del_{item['id']}",
                              on_click=library_store.delete_saved, args=(item["id"],), width="stretch")


# ----------------------------------------------------------------------------- history

def _save_from_history(entry: Dict) -> None:
    library_store.save_item("sentence", entry["source_lang"], entry["entries"], entry["tone"])
    st.session_state["history_message"] = "Saved to your sentences."


def _clear_history() -> None:
    library_store.clear_history()
    st.session_state["history_confirm_clear"] = False


def render_history_page() -> None:
    _header("🕘 History", f"Your last {library_store.HISTORY_LIMIT} translations, saved automatically.")
    message = st.session_state.pop("history_message", "")
    if message:
        st.success(message)

    query = st.text_input("Search", key="history_search", placeholder="Search in any language…")
    entries = [e for e in library_store.list_history() if _matches(e, query)]
    if not entries:
        st.info("No translations yet. Everything you translate shows up here." if not query
                else "No history matches your search.")
        return

    for entry in entries:
        with st.container(border=True):
            tone = _TONE_LABELS.get(entry["tone"], "")
            st.markdown(
                _entries_html(entry["entries"])
                + f'<div class="vb-meta">From {html.escape(language_name(entry["source_lang"]))} · '
                + f'{html.escape(entry["created_at"][:16])}'
                + (f" · tone: {html.escape(tone)}" if tone and entry["tone"] != "natural" else "")
                + "</div>",
                unsafe_allow_html=True,
            )
            listen_buttons(entry["entries"])
            open_col, save_col, delete_col, _spacer = st.columns([1.3, 1, 1, 3.5])
            open_col.button("Open in Cups", key=f"hist_open_{entry['id']}",
                            on_click=_open_in_cups, args=(entry["entries"],), width="stretch")
            save_col.button("⭐ Save", key=f"hist_save_{entry['id']}",
                            on_click=_save_from_history, args=(entry,), width="stretch")
            delete_col.button("Delete", key=f"hist_del_{entry['id']}",
                              on_click=library_store.delete_history, args=(entry["id"],), width="stretch")

    st.divider()
    if st.session_state.get("history_confirm_clear"):
        st.warning("Delete your whole translation history? Saved items are not affected.")
        yes_col, no_col, _spacer = st.columns([1.3, 1, 5])
        yes_col.button("Yes, clear history", type="primary", on_click=_clear_history, width="stretch")
        no_col.button("Cancel", on_click=lambda: st.session_state.update(history_confirm_clear=False),
                      width="stretch")
    else:
        st.button("Clear history", on_click=lambda: st.session_state.update(history_confirm_clear=True))


# ----------------------------------------------------------------------------- slang

def render_slang_page() -> None:
    _header("💬 Slang collection", "Slang and casual expressions the AI explained in your Cups, collected automatically.")
    languages = library_store.slang_languages()
    if not languages:
        st.info("No slang collected yet. When the AI underlines slang in a Cup, it is added here.")
        return
    choice = st.segmented_control(
        "Language", ["all", *languages], default="all", key="slang_filter",
        format_func=lambda code: "All" if code == "all" else language_name(code),
    )
    rows: List[Dict] = library_store.list_slang(None if choice in (None, "all") else choice)
    for row in rows:
        with st.container(border=True):
            reading = f' <span class="vb-slang-reading">({html.escape(row["reading"])})</span>' if row["reading"] else ""
            st.markdown(
                f'<span class="vb-slang-term">{html.escape(row["term"])}</span>{reading} '
                f'<span class="vb-meta">· {html.escape(language_name(row["lang"]))}</span><br>'
                f'{html.escape(row["meaning"])}'
                + (f'<div class="vb-meta" style="margin-top:0.3rem">Seen in: {html.escape(row["example"])}</div>'
                   if row["example"] else ""),
                unsafe_allow_html=True,
            )
            listen_col, delete_col = st.columns([5, 1], vertical_alignment="center")
            with listen_col:
                listen_buttons([(row["lang"], row["term"])], height=38)
            delete_col.button("Delete", key=f"slang_del_{row['id']}",
                              on_click=library_store.delete_slang, args=(row["id"],), width="stretch")


# ----------------------------------------------------------------------------- notes

def _add_note() -> None:
    title = st.session_state.get("new_note_title", "").strip()
    body = st.session_state.get("new_note_body", "").strip()
    if not title and not body:
        return
    library_store.add_note(title or body.splitlines()[0][:60], body)
    st.session_state["new_note_title"] = ""
    st.session_state["new_note_body"] = ""


def _update_note(note_id: int) -> None:
    library_store.update_note(
        note_id,
        st.session_state.get(f"note_title_{note_id}", ""),
        st.session_state.get(f"note_body_{note_id}", ""),
    )


def render_notes_page() -> None:
    _header("📝 Notes", "Your own notes on grammar, words and phrases.")
    with st.container(border=True):
        st.text_input("Title", key="new_note_title", placeholder="e.g. When to use 君 vs あなた")
        st.text_area("Note", key="new_note_body", height=110, placeholder="Write your note…")
        st.button("Add note", type="primary", on_click=_add_note)

    notes = library_store.list_notes()
    if not notes:
        st.caption("No notes yet.")
        return
    for note in notes:
        with st.expander(note["title"] or "Untitled note"):
            st.text_input("Title", value=note["title"], key=f"note_title_{note['id']}")
            st.text_area("Note", value=note["body"], key=f"note_body_{note['id']}", height=150)
            save_col, delete_col, _spacer = st.columns([1, 1, 5])
            save_col.button("Save", key=f"note_save_{note['id']}", type="primary",
                            on_click=_update_note, args=(note["id"],), width="stretch")
            delete_col.button("Delete", key=f"note_del_{note['id']}",
                              on_click=library_store.delete_note, args=(note["id"],), width="stretch")
            st.caption(f"Last edited {note['updated_at'][:16]}")
