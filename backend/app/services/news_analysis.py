"""Rule-based news analysis (Phase 6): classification, sentiment, entity
matching, clustering similarity, impact/confidence scoring.

Deterministic keyword rules — Claude/Fable is never used per article
(AI usage rule: rules first, AI only for high-value reasoning later).
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

# Ordered — first match wins (delisting must precede listing, etc.)
EVENT_TYPE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("hack", re.compile(r"\b(hack(ed|er)?|exploit(ed)?|breach(ed)?|drain(ed)?|stolen)\b", re.I)),
    ("stablecoin_depeg", re.compile(r"\bdepeg(s|ged)?\b", re.I)),
    ("delisting", re.compile(r"\bdelist(s|ed|ing)?\b", re.I)),
    ("listing", re.compile(r"\blist(s|ed|ing)\b", re.I)),
    ("etf_institutional", re.compile(r"\b(etf|blackrock|fidelity|institutional)\b", re.I)),
    ("lawsuit", re.compile(r"\b(lawsuit|sues?|sued|court|charges)\b", re.I)),
    (
        "regulation",
        re.compile(r"\b(sec|cftc|regulat(or|ion|ory)|ban(s|ned)?|crackdown|mica)\b", re.I),
    ),
    ("token_unlock", re.compile(r"\bunlock(s|ed|ing)?\b", re.I)),
    ("token_burn", re.compile(r"\bburn(s|ed|ing)?\b", re.I)),
    ("protocol_upgrade", re.compile(r"\b(upgrade|hard\s?fork|v\d+(\.\d+)?\s+launch)\b", re.I)),
    ("mainnet", re.compile(r"\b(mainnet|testnet)\b", re.I)),
    ("partnership", re.compile(r"\b(partner(s|ship)?|integrat(es|ion)|collaborat)\b", re.I)),
    ("funding", re.compile(r"\b(raises?|raised|funding|series\s+[ab]|seed\s+round)\b", re.I)),
    (
        "exchange_issue",
        re.compile(r"\b(withdraw(al)?s?\s+(halt|suspend)|outage|halts?\s+trading)\b", re.I),
    ),
    ("governance", re.compile(r"\b(governance|proposal|vote[sd]?)\b", re.I)),
    ("whale_movement", re.compile(r"\bwhale(s)?\b", re.I)),
]

BEARISH = re.compile(
    r"\b(hack(ed)?|exploit(ed)?|breach|stolen|drain(ed)?|lawsuit|sue[sd]?|fraud|"
    r"ban(s|ned)?|delist(ed|ing)?|depeg|halt(ed|s)?|outage|insolven|bankrupt|"
    r"crackdown|fine[sd]?|rug)\b",
    re.I,
)
BULLISH = re.compile(
    r"\b(list(s|ed|ing)|launch(es|ed)?|mainnet|upgrade|partner(s|ship)?|"
    r"integrat(es|ion)|raises?|raised|funding|investment|approv(es|ed|al)|"
    r"adoption|burn(s|ed)?|buyback)\b",
    re.I,
)
RUMOR = re.compile(r"\b(rumor|rumour|reportedly|unconfirmed|allegedly|sources\s+say)\b", re.I)

BASE_IMPACT: dict[str, int] = {
    "hack": 85, "stablecoin_depeg": 85, "etf_institutional": 78,
    "delisting": 75, "listing": 70, "regulation": 70, "exchange_issue": 70,
    "lawsuit": 65, "token_unlock": 58, "mainnet": 58, "protocol_upgrade": 55,
    "partnership": 50, "funding": 50, "whale_movement": 45, "token_burn": 45,
    "governance": 40, "other": 25,
}

_STOPWORDS = frozenset(
    "a an the of for to in on with and or as by at from is are was were be after "
    "amid over up down its his her their this that new says said".split()
)

# Symbols that collide with common English words — matched only as $SYM.
AMBIGUOUS_SYMBOLS = frozenset(
    {"ONE", "GAS", "APE", "SUN", "TIME", "PEOPLE", "WAVES", "OP", "ARB", "T",
     "S", "NEAR", "FLOW", "DASH", "ICP", "JUST", "BAND", "STORJ", "REN"}
)


def content_hash(title: str, source: str) -> str:
    normalized = re.sub(r"\W+", " ", title.lower()).strip()
    return hashlib.sha256(f"{source}|{normalized}".encode()).hexdigest()


def classify_event_type(text: str) -> str:
    for event_type, pattern in EVENT_TYPE_RULES:
        if pattern.search(text):
            return event_type
    return "other"


def classify_sentiment(text: str, event_type: str) -> str:
    bearish = bool(BEARISH.search(text))
    bullish = bool(BULLISH.search(text))
    if event_type in {"hack", "stablecoin_depeg", "delisting", "lawsuit", "exchange_issue"}:
        return "bearish"
    if bearish and not bullish:
        return "bearish"
    if bullish and not bearish:
        return "bullish"
    if bullish and bearish:
        return "mixed"
    return "neutral"


def is_rumor(text: str) -> bool:
    return bool(RUMOR.search(text))


def title_tokens(title: str) -> set[str]:
    words = re.sub(r"[^a-z0-9$ ]+", " ", title.lower()).split()
    return {w for w in words if w not in _STOPWORDS and len(w) > 2}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def match_assets(
    text: str, assets: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """assets: [{id, symbol, name}]. Returns matches with relevance + reason.

    Disambiguation: short (<=2 chars) or common-word symbols match only as
    $SYM or via the full project name — 'OP' the word never matches Optimism.
    """
    matches: list[dict[str, Any]] = []
    lower = text.lower()
    for asset in assets:
        symbol = asset["symbol"].upper()
        name = asset["name"].strip()
        dollar = f"${symbol.lower()}" in lower
        name_hit = (
            len(name) >= 4
            and re.search(rf"\b{re.escape(name.lower())}\b", lower) is not None
        )
        plain_symbol_ok = len(symbol) >= 3 and symbol not in AMBIGUOUS_SYMBOLS
        symbol_hit = (
            plain_symbol_ok
            and re.search(rf"\b{re.escape(symbol)}\b", text) is not None
        )
        if dollar:
            matches.append(
                {"asset_id": asset["id"], "relevance": 90, "reason": f"${symbol} tag"}
            )
        elif name_hit:
            matches.append(
                {"asset_id": asset["id"], "relevance": 85, "reason": f"name '{name}'"}
            )
        elif symbol_hit:
            matches.append(
                {"asset_id": asset["id"], "relevance": 70, "reason": f"symbol {symbol}"}
            )
    return matches


def score_event(
    event_type: str,
    *,
    sources_count: int,
    max_credibility: int,
    rumor: bool,
    confirmed: bool,
) -> tuple[int, int]:
    """Returns (impact_score, confidence_score). Deterministic.
    Spec cap: rumor-only news confidence is hard-capped."""
    impact = BASE_IMPACT.get(event_type, 25)
    impact += min(max(sources_count - 1, 0) * 3, 15)
    if confirmed:
        impact += 10
    if rumor:
        impact -= 15
    impact = max(0, min(100, impact))

    confidence = min(95, max_credibility + min(max(sources_count - 1, 0), 3) * 5)
    if rumor and not confirmed:
        confidence = min(confidence, 45)
    return impact, confidence
