"""Aiki translation adapter. No endpoint or payload is assumed without docs."""
from abc import ABC, abstractmethod
from dataclasses import dataclass

from config.settings import Settings, get_settings

# Status values used in TranslationResult.status
STATUS_OK = "ok"
STATUS_NOT_CONFIGURED = "not_configured"      # Aiki integration is unavailable or undocumented
STATUS_NOT_IMPLEMENTED = "not_implemented"    # reserved for a documented but unfinished adapter
STATUS_ERROR = "error"                        # reserved for an attempted request failure


@dataclass
class TranslationResult:
    """What every translation service returns to the UI."""
    status: str
    translated_text: str = ""
    message: str = ""   # Explanation shown to the user when status is not "ok"

    @property
    def ok(self) -> bool:
        return self.status == STATUS_OK


class TranslationService(ABC):
    """Interface the UI depends on. Any replacement service must follow it."""

    @property
    @abstractmethod
    def is_connected(self) -> bool:
        """True only when translations can really be produced."""

    @abstractmethod
    def translate(self, text: str, source_language: str, target_language: str) -> TranslationResult:
        """Translate text. Must never invent a translation if the request fails."""


class AikiTranslationService(TranslationService):
    """Adapter boundary for Aiki, intentionally inactive until its API is known."""

    def __init__(self, settings: Settings):
        # FUTURE AIKI INTEGRATION: Supply only values confirmed by Aiki documentation.
        self._endpoint = settings.aiki_endpoint
        self._auth_token = settings.aiki_auth_token

    @property
    def is_connected(self) -> bool:
        # A configured endpoint/token does not prove a working API contract.
        return False

    def translate(self, text: str, source_language: str, target_language: str) -> TranslationResult:
        if self._endpoint or self._auth_token:
            message = "Aiki settings are present, but translation is inactive until its API documentation is available."
        else:
            message = "Aiki is not configured. Translation remains unavailable; no translation was generated."
        return TranslationResult(status=STATUS_NOT_CONFIGURED, message=message)

    def _request_translation(self, text: str, source_language: str, target_language: str) -> str:
        """
        FUTURE AIKI INTEGRATION: Implement this only after Aiki supplies its API contract.

        Inputs:
          text             - the text typed by the user
          source_language  - a code from config/languages.py, or "auto" for detection
          target_language  - a code from config/languages.py

        Return the translated string. Raise an exception if the request fails.

                Configuration points to resolve from documentation:
                    - endpoint ........ self._endpoint
                    - authentication .. self._auth_token and the documented auth scheme
                    - request format .. text, source, and target mapping
                    - response parsing  documented translated-text field and errors

                Do not send a request or assume parameter names until those details are known.
        """
        raise NotImplementedError


def get_translation_service() -> TranslationService:
    """Return the Aiki boundary; configuration alone never enables fake requests."""
    return AikiTranslationService(get_settings())
