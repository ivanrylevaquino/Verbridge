"""
Shared access to the Aiki Labs API (OpenAI-compatible chat completions).

Used by translation, romanization, grammar analysis and word choices. Configured
with AIKI_ENDPOINT (base URL), AIKI_AUTH_TOKEN and AIKI_MODEL. The Verbi tutor uses
its own LLM_* settings in services/tutor_service.py.
"""
from typing import Dict, List

from config.settings import get_settings

# CONFIGURATION: Upper bound on output length. The course key allows at most 500.
MAX_COMPLETION_TOKENS = 500
REQUEST_TIMEOUT_SECONDS = 60
# CONFIGURATION: "none" answers fastest; "low" thinks first and took about twice as long
# in testing. Set explicitly so a change to the key's saved settings cannot slow the app.
REASONING_EFFORT = "none"


class AikiTruncated(RuntimeError):
    """The reply hit the token limit, so it is incomplete and must not be shown as final."""


def aiki_is_configured() -> bool:
    settings = get_settings()
    return bool(settings.aiki_endpoint and settings.aiki_auth_token and settings.aiki_model)


def aiki_complete(messages: List[Dict[str, str]]) -> str:
    """Send chat messages to Aiki and return the reply text. Raises on any failure."""
    from openai import OpenAI  # imported lazily so the app starts without it

    settings = get_settings()
    client = OpenAI(
        api_key=settings.aiki_auth_token,
        base_url=settings.aiki_endpoint,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response = client.chat.completions.create(
        model=settings.aiki_model,
        messages=messages,
        max_completion_tokens=MAX_COMPLETION_TOKENS,
        reasoning_effort=REASONING_EFFORT,
    )
    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise AikiTruncated("text is too long for one request; split it into shorter parts")
    return (choice.message.content or "").strip()
