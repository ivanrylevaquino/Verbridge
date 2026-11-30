"""
Cup editor: an editable text box with grammar highlighting shown inside it.

Python stays the owner of each Cup's text (st.session_state["text_<cup id>"]).
The editor reports the learner's edits as {"text", "version"}; Python bumps the
version whenever it replaces the text itself (translation, clearing), so stale
editor values are never written back over newer text.
"""
from pathlib import Path
from typing import Dict, List, Optional

import streamlit.components.v1 as stc

_FRONTEND = Path(__file__).parent / "cup_editor_frontend"
_cup_editor = stc.declare_component("cup_editor", path=str(_FRONTEND))


def cup_editor(
    *,
    text: str,
    version: int,
    pieces: List[Dict],
    annotated_text: Optional[str],
    placeholder: str,
    max_chars: int,
    height: int,
    key: str,
    speech_lang: str = "en-US",
) -> Optional[Dict]:
    """Render the editor. Returns the last {"text", "version"} the learner sent, or None."""
    return _cup_editor(
        text=text,
        version=version,
        pieces=pieces,
        annotated_text=annotated_text,
        placeholder=placeholder,
        max_chars=max_chars,
        height=height,
        speech_lang=speech_lang,
        key=key,
        default=None,
    )
