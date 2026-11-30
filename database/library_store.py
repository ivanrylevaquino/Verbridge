"""
Local SQLite storage for the learner's library: saved sentences and phrases,
translation history, the slang collection and notes.

Storage modes (STORAGE_MODE setting, in .env or Streamlit secrets):
  - "local" (default): the same local database file as database/local_store.py
    (data/wordcups.sqlite3, or WORDCUPS_DB_PATH), only its own tables, created on first use.
  - "session": an in-memory database per browser session. Use this when deployed
    (e.g. Streamlit Community Cloud), where one file would be shared by every visitor
    and wiped on restart. Each visitor then sees only their own items.

A saved item or history entry keeps every Cup's text together as an ordered list of
[language code, text] pairs, stored as JSON.
"""
import json
import sqlite3
from typing import Dict, List, Optional, Sequence, Tuple

from config.settings import get_settings
from database.local_store import _database_path

# CONFIGURATION: How many history entries to keep (oldest are removed first).
HISTORY_LIMIT = 200

Entries = List[Tuple[str, str]]   # [(language code, text), ...] in Cup order

_SCHEMA = """
CREATE TABLE IF NOT EXISTS library_saved (
    id          INTEGER PRIMARY KEY,
    kind        TEXT NOT NULL DEFAULT 'sentence' CHECK (kind IN ('sentence', 'phrase')),
    source_lang TEXT NOT NULL,
    entries     TEXT NOT NULL,
    tone        TEXT NOT NULL DEFAULT '',
    note        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS library_history (
    id          INTEGER PRIMARY KEY,
    source_lang TEXT NOT NULL,
    entries     TEXT NOT NULL,
    tone        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS library_slang (
    id         INTEGER PRIMARY KEY,
    lang       TEXT NOT NULL,
    term       TEXT NOT NULL,
    reading    TEXT NOT NULL DEFAULT '',
    meaning    TEXT NOT NULL DEFAULT '',
    example    TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (lang, term)
);
CREATE TABLE IF NOT EXISTS tutor_notebook (
    id          INTEGER PRIMARY KEY,
    verb        TEXT NOT NULL,
    level       TEXT NOT NULL DEFAULT '',
    original    TEXT NOT NULL,
    corrected   TEXT NOT NULL DEFAULT '',
    is_correct  INTEGER NOT NULL DEFAULT 0,
    feedback    TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tutor_events (
    id         INTEGER PRIMARY KEY,
    task       TEXT NOT NULL,
    outcome    TEXT NOT NULL,
    defense    TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tutor_reports (
    id         INTEGER PRIMARY KEY,
    task       TEXT NOT NULL,
    request    TEXT NOT NULL DEFAULT '',
    response   TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS library_notes (
    id         INTEGER PRIMARY KEY,
    title      TEXT NOT NULL DEFAULT '',
    body       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

_initialized = False


def _session_connection() -> sqlite3.Connection:
    """One in-memory database per browser session (STORAGE_MODE=session)."""
    import streamlit as st

    connection = st.session_state.get("_library_db")
    if connection is None:
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.executescript(_SCHEMA)
        st.session_state["_library_db"] = connection
    return connection


def _connect() -> sqlite3.Connection:
    global _initialized
    if get_settings().storage_mode == "session":
        return _session_connection()
    path = _database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    if not _initialized:
        connection.executescript(_SCHEMA)
        _initialized = True
    return connection


def _dump(entries: Sequence[Tuple[str, str]]) -> str:
    return json.dumps([[lang, text] for lang, text in entries], ensure_ascii=False)


def _row(row: sqlite3.Row) -> Dict:
    item = dict(row)
    if "entries" in item:
        item["entries"] = [tuple(pair) for pair in json.loads(item["entries"])]
    return item


# ----------------------------------------------------------------------------- saved items

def save_item(kind: str, source_lang: str, entries: Entries, tone: str = "") -> int:
    with _connect() as connection:
        cursor = connection.execute(
            "INSERT INTO library_saved (kind, source_lang, entries, tone) VALUES (?, ?, ?, ?)",
            (kind, source_lang, _dump(entries), tone),
        )
        return int(cursor.lastrowid)


def list_saved(kind: Optional[str] = None) -> List[Dict]:
    with _connect() as connection:
        if kind:
            rows = connection.execute(
                "SELECT * FROM library_saved WHERE kind = ? ORDER BY id DESC", (kind,)
            ).fetchall()
        else:
            rows = connection.execute("SELECT * FROM library_saved ORDER BY id DESC").fetchall()
    return [_row(r) for r in rows]


def update_saved(item_id: int, *, note: Optional[str] = None, kind: Optional[str] = None) -> None:
    with _connect() as connection:
        if note is not None:
            connection.execute("UPDATE library_saved SET note = ? WHERE id = ?", (note, item_id))
        if kind is not None:
            connection.execute("UPDATE library_saved SET kind = ? WHERE id = ?", (kind, item_id))


def delete_saved(item_id: int) -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM library_saved WHERE id = ?", (item_id,))


# ----------------------------------------------------------------------------- history

def add_history(source_lang: str, entries: Entries, tone: str = "") -> None:
    with _connect() as connection:
        connection.execute(
            "INSERT INTO library_history (source_lang, entries, tone) VALUES (?, ?, ?)",
            (source_lang, _dump(entries), tone),
        )
        connection.execute(
            """DELETE FROM library_history WHERE id NOT IN
               (SELECT id FROM library_history ORDER BY id DESC LIMIT ?)""",
            (HISTORY_LIMIT,),
        )


def list_history(limit: int = HISTORY_LIMIT) -> List[Dict]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM library_history ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [_row(r) for r in rows]


def delete_history(entry_id: int) -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM library_history WHERE id = ?", (entry_id,))


def clear_history() -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM library_history")


# ----------------------------------------------------------------------------- slang

def add_slang(lang: str, term: str, reading: str, meaning: str, example: str) -> None:
    """Add a slang entry; an entry already collected for the same language and term is kept."""
    term = term.strip()
    if not term:
        return
    with _connect() as connection:
        connection.execute(
            """INSERT INTO library_slang (lang, term, reading, meaning, example)
               VALUES (?, ?, ?, ?, ?) ON CONFLICT(lang, term) DO NOTHING""",
            (lang, term, reading.strip(), meaning.strip(), example.strip()),
        )


def list_slang(lang: Optional[str] = None) -> List[Dict]:
    with _connect() as connection:
        if lang:
            rows = connection.execute(
                "SELECT * FROM library_slang WHERE lang = ? ORDER BY id DESC", (lang,)
            ).fetchall()
        else:
            rows = connection.execute("SELECT * FROM library_slang ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def slang_languages() -> List[str]:
    with _connect() as connection:
        rows = connection.execute("SELECT DISTINCT lang FROM library_slang ORDER BY lang").fetchall()
    return [r["lang"] for r in rows]


def delete_slang(entry_id: int) -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM library_slang WHERE id = ?", (entry_id,))


# ----------------------------------------------------------------------------- notes

def add_note(title: str, body: str) -> int:
    with _connect() as connection:
        cursor = connection.execute(
            "INSERT INTO library_notes (title, body) VALUES (?, ?)", (title.strip(), body)
        )
        return int(cursor.lastrowid)


def update_note(note_id: int, title: str, body: str) -> None:
    with _connect() as connection:
        connection.execute(
            "UPDATE library_notes SET title = ?, body = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (title.strip(), body, note_id),
        )


def delete_note(note_id: int) -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM library_notes WHERE id = ?", (note_id,))


def list_notes() -> List[Dict]:
    with _connect() as connection:
        rows = connection.execute("SELECT * FROM library_notes ORDER BY updated_at DESC, id DESC").fetchall()
    return [dict(r) for r in rows]


# ----------------------------------------------------------------------------- tutor notebook

def add_notebook_entry(verb: str, level: str, original: str, corrected: str, is_correct: bool, feedback: Dict) -> int:
    with _connect() as connection:
        cursor = connection.execute(
            """INSERT INTO tutor_notebook (verb, level, original, corrected, is_correct, feedback)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (verb, level, original, corrected, int(is_correct), json.dumps(feedback, ensure_ascii=False)),
        )
        return int(cursor.lastrowid)


def list_notebook(verb: Optional[str] = None) -> List[Dict]:
    with _connect() as connection:
        if verb:
            rows = connection.execute(
                "SELECT * FROM tutor_notebook WHERE verb = ? ORDER BY id DESC", (verb,)
            ).fetchall()
        else:
            rows = connection.execute("SELECT * FROM tutor_notebook ORDER BY id DESC").fetchall()
    items = []
    for row in rows:
        item = dict(row)
        item["feedback"] = json.loads(item["feedback"] or "{}")
        items.append(item)
    return items


def recent_mistake_types(limit: int = 5) -> List[str]:
    """Most recent mistake types from the notebook, used to adapt the tutor's focus."""
    types: List[str] = []
    for entry in list_notebook()[:20]:
        for mistake in entry["feedback"].get("mistakes", []):
            kind = str(mistake.get("type", "")).strip()
            if kind and kind not in types:
                types.append(kind)
            if len(types) >= limit:
                return types
    return types


def delete_notebook_entry(entry_id: int) -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM tutor_notebook WHERE id = ?", (entry_id,))


# ----------------------------------------------------------------------------- tutor safety log

def log_tutor_event(task: str, outcome: str, defense: str = "") -> None:
    """Record only the outcome type (ok / refused / blocked / error), never the learner's text."""
    with _connect() as connection:
        connection.execute(
            "INSERT INTO tutor_events (task, outcome, defense) VALUES (?, ?, ?)", (task, outcome, defense)
        )


def list_tutor_events(limit: int = 100) -> List[Dict]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM tutor_events ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def add_tutor_report(task: str, request: str, response: Dict) -> None:
    with _connect() as connection:
        connection.execute(
            "INSERT INTO tutor_reports (task, request, response) VALUES (?, ?, ?)",
            (task, request[:500], json.dumps(response, ensure_ascii=False)),
        )
