"""
Listen buttons for the library pages (saved sentences, history, slang).

Uses the browser's built-in speech voices through the same script as the Cup editor
(components/cup_editor_frontend/speech.js), so no API key or service is needed.
"""
import html
import json
from pathlib import Path
from typing import Sequence, Tuple

import streamlit.components.v1 as stc

from config.languages import language_name

# CONFIGURATION: Browser speech locale for each language code in config/languages.py.
SPEECH_LOCALES = {
    "en": "en-US", "es": "es-ES", "fr": "fr-FR", "de": "de-DE", "it": "it-IT",
    "pt": "pt-BR", "id": "id-ID", "tl": "fil-PH", "ceb": "fil-PH", "vi": "vi-VN",
    "tr": "tr-TR", "ja": "ja-JP", "zh-CN": "zh-CN", "zh-TW": "zh-TW", "ko": "ko-KR",
    "ru": "ru-RU", "ar": "ar-SA", "hi": "hi-IN",
}

_SPEECH_JS = (Path(__file__).parent / "cup_editor_frontend" / "speech.js").read_text(encoding="utf-8")


def speech_locale(language_code: str) -> str:
    return SPEECH_LOCALES.get(language_code, language_code)


def listen_buttons(items: Sequence[Tuple[str, str]], height: int = 44) -> None:
    """One row of 🔊 buttons, one per (language code, text) pair."""
    items = [(lang, text) for lang, text in items if text and text.strip()]
    if not items:
        return
    buttons = "".join(
        f'<button type="button" data-i="{i}">🔊 {html.escape(language_name(lang))}</button>'
        for i, (lang, _text) in enumerate(items)
    )
    payload = json.dumps([[speech_locale(lang), text] for lang, text in items], ensure_ascii=False)
    payload = payload.replace("</", "<\\/")
    stc.html(
        f"""
<style>
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  .row {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
  button {{ border: 1px solid #cbd5e1; background: #fff; color: #1e293b; border-radius: 999px;
           padding: 3px 10px; font: inherit; font-size: 13px; cursor: pointer; }}
  button:hover {{ border-color: #2563eb; color: #1d4ed8; }}
  button[data-speaking="1"] {{ background: #eff6ff; border-color: #2563eb; color: #1d4ed8; }}
  .msg {{ font-size: 12px; color: #b45309; }}
</style>
<div class="row">{buttons}<span class="msg" id="msg"></span></div>
<script>{_SPEECH_JS}</script>
<script>
  const items = {payload};
  const msg = document.getElementById("msg");
  document.querySelectorAll("button[data-i]").forEach(function (b) {{
    b.addEventListener("click", function () {{
      const item = items[Number(b.dataset.i)];
      VerbridgeSpeech.toggle(item[1], item[0], b, function (m) {{ msg.textContent = m; }});
    }});
  }});
</script>
""",
        height=height,
    )
