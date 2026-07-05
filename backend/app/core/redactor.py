"""SecretRedactor — defense-in-depth secret detection.

Two modes:
  * ``scan(text)``   -> list of matched categories. Used later (Phase 8) to
                        BLOCK outbound AI prompts that contain anything
                        secret-shaped.
  * ``redact(text)`` -> text with matches replaced by ``[REDACTED:<category>]``.
                        Used by the logging filter so even a buggy log call
                        cannot emit a key.

In addition to static patterns (from 06_SECURITY_RULES.md), every secret value
stored through the integration service is registered here at runtime, so exact
stored values are always caught regardless of shape.

Only category names ever appear in logs — never matched text.
"""

from __future__ import annotations

import re

# (category, compiled pattern). Order matters only for readability; all
# patterns are always applied.
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    # Specific env-var patterns MUST precede the generic api_key= pattern,
    # otherwise e.g. COINGECKO_API_KEY=... is partially consumed by it.
    ("x_api_secret", re.compile(r"X_API_SECRET\S*")),
    ("coingecko_key_env", re.compile(r"COINGECKO_API_KEY\S*")),
    ("private_key", re.compile(r"PRIVATE_KEY\S*")),
    ("seed_phrase", re.compile(r"SEED_PHRASE\S*")),
    ("database_url_env", re.compile(r"DATABASE_URL=\S+")),
    ("anthropic_key", re.compile(r"sk-ant-[A-Za-z0-9_\-]{4,}")),
    ("bearer_token", re.compile(r"Bearer\s+[A-Za-z0-9._~+/\-]{8,}=*")),
    ("api_key_param", re.compile(r"api_key=[^\s&\"']+", re.IGNORECASE)),
    ("postgres_dsn_with_password", re.compile(r"postgres(?:ql)?(?:\+\w+)?://[^\s/:]+:[^\s/@]+@\S+")),
    # Generic high-entropy token heuristic. Over-redaction is the safe
    # failure mode (accepted risk #10 in the Phase 1 plan).
    ("high_entropy_token", re.compile(r"\b[A-Za-z0-9+/=_\-]{40,}\b")),
]

_MIN_REGISTERED_LENGTH = 6


class SecretRedactor:
    def __init__(self) -> None:
        self._known_secrets: set[str] = set()

    def register_secret(self, value: str | None) -> None:
        """Register an exact secret value (e.g. a stored API key)."""
        if value and len(value) >= _MIN_REGISTERED_LENGTH:
            self._known_secrets.add(value)

    def clear_registered(self) -> None:
        self._known_secrets.clear()

    def scan(self, text: str) -> list[str]:
        """Return matched categories (empty list means clean)."""
        if not text:
            return []
        categories: list[str] = []
        for secret in self._known_secrets:
            if secret in text:
                categories.append("stored_secret")
                break
        for category, pattern in PATTERNS:
            if pattern.search(text):
                categories.append(category)
        return categories

    def redact(self, text: str) -> str:
        """Replace all matches with [REDACTED:<category>]."""
        if not text:
            return text
        # Exact stored values first (longest first, to avoid partial overlap).
        for secret in sorted(self._known_secrets, key=len, reverse=True):
            if secret in text:
                text = text.replace(secret, "[REDACTED:stored_secret]")
        for category, pattern in PATTERNS:
            text = pattern.sub(f"[REDACTED:{category}]", text)
        return text


# Process-wide singleton. The logging filter and (later) the AI prompt gate
# share this instance so runtime-registered secrets are covered everywhere.
redactor = SecretRedactor()
