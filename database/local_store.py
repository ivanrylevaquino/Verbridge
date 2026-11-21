"""Local SQLite persistence for cups, vocabulary, practice, and progress."""
import os
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional


DEFAULT_CUPS = (
    ("en", "English", "English language writing cup."),
    ("ja", "Japanese", "Japanese language writing cup."),
    ("ko", "Korean", "Korean language writing cup."),
)


def _database_path() -> Path:
    configured = os.getenv("WORDCUPS_DB_PATH")
    if configured:
        return Path(configured).expanduser()
    return Path(__file__).resolve().parent.parent / "data" / "wordcups.sqlite3"


def _connect() -> sqlite3.Connection:
    path = _database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize() -> None:
    """Create the local schema and ensure all three default cups exist."""
    with _connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                display_name TEXT NOT NULL DEFAULT 'Local learner',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS cups (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS vocabulary_entries (
                id INTEGER PRIMARY KEY,
                term TEXT NOT NULL,
                entry_type TEXT NOT NULL DEFAULT 'word',
                language_code TEXT NOT NULL DEFAULT 'en',
                meaning TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS cup_vocabulary (
                cup_id TEXT NOT NULL REFERENCES cups(id) ON DELETE CASCADE,
                vocabulary_id INTEGER NOT NULL REFERENCES vocabulary_entries(id) ON DELETE CASCADE,
                PRIMARY KEY (cup_id, vocabulary_id)
            );
            CREATE TABLE IF NOT EXISTS practice_sessions (
                id INTEGER PRIMARY KEY,
                cup_id TEXT NOT NULL REFERENCES cups(id) ON DELETE CASCADE,
                vocabulary_id INTEGER REFERENCES vocabulary_entries(id) ON DELETE SET NULL,
                language_code TEXT NOT NULL,
                started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS sentences (
                id INTEGER PRIMARY KEY,
                session_id INTEGER NOT NULL REFERENCES practice_sessions(id) ON DELETE CASCADE,
                sentence_type TEXT NOT NULL,
                original_text TEXT NOT NULL,
                translated_text TEXT,
                translation_status TEXT NOT NULL DEFAULT 'not_requested',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS translations (
                id INTEGER PRIMARY KEY,
                sentence_id INTEGER REFERENCES sentences(id) ON DELETE CASCADE,
                vocabulary_id INTEGER REFERENCES vocabulary_entries(id) ON DELETE CASCADE,
                source_language TEXT NOT NULL,
                target_language TEXT NOT NULL,
                source_text TEXT NOT NULL,
                translated_text TEXT,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK (sentence_id IS NOT NULL OR vocabulary_id IS NOT NULL)
            );
            CREATE TABLE IF NOT EXISTS chat_conversations (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL DEFAULT 'Language practice',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY,
                conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS user_progress (
                id INTEGER PRIMARY KEY,
                cup_id TEXT NOT NULL REFERENCES cups(id) ON DELETE CASCADE,
                vocabulary_id INTEGER REFERENCES vocabulary_entries(id) ON DELETE CASCADE,
                practice_count INTEGER NOT NULL DEFAULT 0,
                last_practiced_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (cup_id, vocabulary_id)
            );
            """
        )
        connection.executemany(
            "INSERT OR IGNORE INTO cups (id, name, description, is_default) VALUES (?, ?, ?, 1)",
            DEFAULT_CUPS,
        )


def list_cups() -> List[Dict]:
    initialize()
    with _connect() as connection:
        rows = connection.execute(
            """SELECT c.*, COUNT(cv.vocabulary_id) AS vocabulary_count
               FROM cups c LEFT JOIN cup_vocabulary cv ON cv.cup_id = c.id
               GROUP BY c.id
               ORDER BY c.is_default DESC,
                        CASE c.id
                            WHEN 'en' THEN 0
                            WHEN 'ja' THEN 1
                            WHEN 'ko' THEN 2
                            ELSE 3
                        END,
                        c.created_at, c.name"""
        ).fetchall()
    return [dict(row) for row in rows]


def create_cup(name: str) -> str:
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Enter a name for the cup.")
    initialize()
    with _connect() as connection:
        cursor = connection.execute(
            "INSERT INTO cups (id, name) VALUES (lower(hex(randomblob(16))), ?)",
            (clean_name,),
        )
        row = connection.execute("SELECT id FROM cups WHERE rowid = ?", (cursor.lastrowid,)).fetchone()
        return str(row["id"])


def rename_cup(cup_id: str, name: str) -> None:
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Enter a name for the cup.")
    with _connect() as connection:
        result = connection.execute(
            "UPDATE cups SET name = ? WHERE id = ? AND is_default = 0",
            (clean_name, cup_id),
        )
        if result.rowcount == 0:
            raise ValueError("Default cups cannot be renamed, or the cup no longer exists.")


def delete_cup(cup_id: str) -> None:
    with _connect() as connection:
        result = connection.execute("DELETE FROM cups WHERE id = ? AND is_default = 0", (cup_id,))
        if result.rowcount == 0:
            raise ValueError("Default cups cannot be deleted, or the cup no longer exists.")


def add_vocabulary(
    cup_id: str,
    term: str,
    entry_type: str,
    language_code: str,
    meaning: str = "",
) -> int:
    clean_term = term.strip()
    if not clean_term:
        raise ValueError("Enter a vocabulary word or verb.")
    initialize()
    with _connect() as connection:
        existing = connection.execute(
            """SELECT ve.id FROM vocabulary_entries ve
               JOIN cup_vocabulary cv ON cv.vocabulary_id = ve.id
               WHERE cv.cup_id = ? AND ve.term = ? AND ve.language_code = ?""",
            (cup_id, clean_term, language_code),
        ).fetchone()
        if existing:
            raise ValueError("That entry is already in this cup.")
        cursor = connection.execute(
            "INSERT INTO vocabulary_entries (term, entry_type, language_code, meaning) VALUES (?, ?, ?, ?)",
            (clean_term, entry_type, language_code, meaning.strip()),
        )
        vocabulary_id = cursor.lastrowid
        connection.execute(
            "INSERT INTO cup_vocabulary (cup_id, vocabulary_id) VALUES (?, ?)",
            (cup_id, vocabulary_id),
        )
        return int(vocabulary_id)


def list_vocabulary(cup_id: str) -> List[Dict]:
    initialize()
    with _connect() as connection:
        rows = connection.execute(
            """SELECT ve.* FROM vocabulary_entries ve
               JOIN cup_vocabulary cv ON cv.vocabulary_id = ve.id
               WHERE cv.cup_id = ? ORDER BY ve.term COLLATE NOCASE""",
            (cup_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def delete_vocabulary(cup_id: str, vocabulary_id: int) -> None:
    with _connect() as connection:
        connection.execute(
            "DELETE FROM cup_vocabulary WHERE cup_id = ? AND vocabulary_id = ?",
            (cup_id, vocabulary_id),
        )
        connection.execute(
            """DELETE FROM vocabulary_entries WHERE id = ?
               AND NOT EXISTS (SELECT 1 FROM cup_vocabulary WHERE vocabulary_id = ?)""",
            (vocabulary_id, vocabulary_id),
        )


def save_practice(
    cup_id: str,
    vocabulary_id: Optional[int],
    language_code: str,
    sentence_type: str,
    original_text: str,
    translation_language: str,
    translated_text: Optional[str] = None,
    translation_status: str = "not_requested",
) -> int:
    initialize()
    with _connect() as connection:
        session = connection.execute(
            "INSERT INTO practice_sessions (cup_id, vocabulary_id, language_code) VALUES (?, ?, ?)",
            (cup_id, vocabulary_id, language_code),
        )
        cursor = connection.execute(
            """INSERT INTO sentences
               (session_id, sentence_type, original_text, translated_text, translation_status)
               VALUES (?, ?, ?, ?, ?)""",
            (session.lastrowid, sentence_type, original_text, translated_text, translation_status),
        )
        if translation_status != "not_requested":
            connection.execute(
                """INSERT INTO translations
                   (sentence_id, source_language, target_language, source_text, translated_text, status)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (cursor.lastrowid, language_code, translation_language, original_text, translated_text, translation_status),
            )
        if vocabulary_id is not None:
            connection.execute(
                """INSERT INTO user_progress (cup_id, vocabulary_id, practice_count)
                   VALUES (?, ?, 1)
                   ON CONFLICT(cup_id, vocabulary_id) DO UPDATE SET
                   practice_count = practice_count + 1, last_practiced_at = CURRENT_TIMESTAMP""",
                (cup_id, vocabulary_id),
            )
        return int(cursor.lastrowid)


def record_vocabulary_translation(
    vocabulary_id: int,
    source_language: str,
    target_language: str,
    source_text: str,
    translated_text: Optional[str],
    status: str,
) -> None:
    initialize()
    with _connect() as connection:
        connection.execute(
            """INSERT INTO translations
               (vocabulary_id, source_language, target_language, source_text, translated_text, status)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (vocabulary_id, source_language, target_language, source_text, translated_text, status),
        )


def cup_progress(cup_id: str) -> Dict[str, int]:
    initialize()
    with _connect() as connection:
        row = connection.execute(
            """SELECT COUNT(*) AS sessions,
                      COUNT(DISTINCT CASE WHEN ps.vocabulary_id IS NOT NULL THEN ps.vocabulary_id END) AS words_practiced
               FROM practice_sessions ps WHERE ps.cup_id = ?""",
            (cup_id,),
        ).fetchone()
    return dict(row)