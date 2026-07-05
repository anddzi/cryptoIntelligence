"""Deep Analysis output contract: strict JSON schema, forbidden vocabulary,
status ladder including the never-reachable Strong Setup (parsed, then
clamped)."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, Field, ValidationError

AI_STATUS_LADDER = [
    "Avoid",
    "High Risk",
    "Watch",
    "Needs Confirmation",
    "Potential Setup",
    "Strong Setup",  # parseable but always clamped in MVP v1
]

FORBIDDEN = re.compile(
    r"\b(buy\s+now|sell\s+now|long\s+now|short\s+now|guaranteed|risk[-\s]?free|"
    r"must\s+enter|all[-\s]?in|go\s+all\s+in|sure\s+profit|safe\s+entry)\b",
    re.I,
)


class DeepAnalysisOutput(BaseModel):
    asset: str
    status: str
    confidence: int = Field(ge=0, le=100)
    summary: str
    bullish_factors: list[str] = []
    bearish_factors: list[str] = []
    risk_factors: list[str] = []
    what_to_watch: list[str] = []
    invalidation_conditions: list[str] = []
    missing_data: list[str] = []
    time_horizon: str = "short-term"
    market_regime_context: str = "unavailable"
    decision_support_note: str = ""


class AIOutputError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text


def parse_and_validate(raw: str) -> DeepAnalysisOutput:
    """Raises AIOutputError on any contract violation."""
    try:
        data: dict[str, Any] = json.loads(_strip_fences(raw))
    except json.JSONDecodeError as exc:
        raise AIOutputError(f"invalid_json: {exc.msg}") from exc
    try:
        output = DeepAnalysisOutput.model_validate(data)
    except ValidationError as exc:
        raise AIOutputError(f"schema_violation: {exc.errors()[0]['msg']}") from exc
    if output.status not in AI_STATUS_LADDER:
        raise AIOutputError(f"unknown_status: {output.status}")
    haystack = " ".join(
        [output.summary, output.decision_support_note]
        + output.bullish_factors
        + output.bearish_factors
        + output.what_to_watch
    )
    match = FORBIDDEN.search(haystack)
    if match:
        raise AIOutputError(f"forbidden_vocabulary: '{match.group(0)}'")
    return output


def clamp_status(ai_status: str, ceiling: str, ladder: list[str]) -> tuple[str, bool]:
    """Clamps the AI status to the deterministic ceiling. Returns
    (final_status, was_clamped). The AI can lower a status, never raise it."""
    ai_index = AI_STATUS_LADDER.index(ai_status)
    ceiling_index = ladder.index(ceiling) if ceiling in ladder else 0
    if ai_index > ceiling_index:
        return ladder[ceiling_index], True
    # AI status within ceiling — map through the deterministic ladder
    return ladder[min(ai_index, len(ladder) - 1)], False
