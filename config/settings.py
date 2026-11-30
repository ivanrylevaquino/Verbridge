"""
Central place for all configuration.

Values are read from environment variables. For local development, put them in a
".env" file (copy ".env.example" to ".env"). Nothing here is required: every
setting has a safe default so the app starts without any keys.

WHERE THINGS GO:
    - Aiki translation ..... .env file (AIKI_ENDPOINT, AIKI_AUTH_TOKEN, AIKI_MODEL)
    - Chatbot configuration  .env file (LLM_API_KEY, LLM_API_URL, LLM_MODEL)
  - Default languages ..... .env file (DEFAULT_SOURCE_LANGUAGE / DEFAULT_TARGET_LANGUAGE)
                            or change the fallback values below
  - Database credentials .. .env file (DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME)
  - Storage mode .......... STORAGE_MODE=local (default) or session (use when deployed)

Every value can also come from Streamlit secrets (.streamlit/secrets.toml locally, or the
"Secrets" box on Streamlit Community Cloud). Environment variables win when both are set.
"""
import os
from dataclasses import dataclass

try:
    # python-dotenv reads the ".env" file into environment variables.
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
except ImportError:
    # The app still works without python-dotenv; variables must then be set in the shell.
    pass


def _int_env(name: str, fallback: int) -> int:
    """Read an integer setting, using the fallback if it is missing or invalid."""
    try:
        return int(_env(name) or fallback)
    except ValueError:
        return fallback


def _secret(name: str) -> str:
    """Read a value from Streamlit secrets (.streamlit/secrets.toml or the Cloud "Secrets" box)."""
    try:
        import streamlit as st

        value = st.secrets.get(name)
        return str(value) if value not in (None, "") else ""
    except Exception:  # no secrets file, or running outside Streamlit
        return ""


def _env(name: str, fallback: str = "") -> str:
    """Read a setting from the environment / .env, then Streamlit secrets; empty counts as missing."""
    return os.getenv(name) or _secret(name) or fallback


def get_settings() -> "Settings":
    """Build a fresh Settings object so edits to .env apply after an app restart."""
    return Settings(
        # CONFIGURATION: Change the default source language here (or set it in .env).
        default_source_language=_env("DEFAULT_SOURCE_LANGUAGE", "en"),
        # CONFIGURATION: Change the default target language here (or set it in .env).
        default_target_language=_env("DEFAULT_TARGET_LANGUAGE", "ja"),
        # CONFIGURATION: Change the maximum input length here (or set it in .env).
        max_input_chars=_int_env("MAX_INPUT_CHARS", 5000),
        # Aiki translation (OpenAI-compatible base URL, key and model).
        aiki_endpoint=_env("AIKI_ENDPOINT"),
        aiki_auth_token=_env("AIKI_AUTH_TOKEN"),
        aiki_model=_env("AIKI_MODEL"),
        # Chatbot credentials (OpenAI-compatible base URL, key and model).
        llm_api_key=_env("LLM_API_KEY"),
        llm_api_url=_env("LLM_API_URL"),
        llm_model=_env("LLM_MODEL"),
        # CONFIGURATION: Database credentials are read from the .env file.
        db_host=_env("DB_HOST", "localhost"),
        db_port=_int_env("DB_PORT", 3306),
        db_user=_env("DB_USER"),
        db_password=_env("DB_PASSWORD"),
        db_name=_env("DB_NAME"),
        # "local" keeps the library in data/wordcups.sqlite3; "session" keeps it per browser session.
        storage_mode=_env("STORAGE_MODE", "local").lower(),
    )


@dataclass(frozen=True)
class Settings:
    default_source_language: str
    default_target_language: str
    max_input_chars: int
    aiki_endpoint: str
    aiki_auth_token: str
    aiki_model: str
    llm_api_key: str
    llm_api_url: str
    llm_model: str
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    storage_mode: str
