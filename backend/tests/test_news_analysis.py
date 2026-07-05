from __future__ import annotations

from app.services import news_analysis as na


def test_event_classification_priority() -> None:
    assert na.classify_event_type("Exchange delists token X") == "delisting"
    assert na.classify_event_type("Binance lists new token") == "listing"
    assert na.classify_event_type("Protocol hacked for $50M") == "hack"
    assert na.classify_event_type("SEC sues exchange") == "lawsuit"
    assert na.classify_event_type("Spot ETF approval decision") == "etf_institutional"
    assert na.classify_event_type("Team announces token unlock schedule") == "token_unlock"
    assert na.classify_event_type("Weather is nice today") == "other"


def test_sentiment_rules() -> None:
    assert na.classify_sentiment("Protocol hacked", "hack") == "bearish"
    assert na.classify_sentiment("Binance lists token", "listing") == "bullish"
    assert na.classify_sentiment("Team ships upgrade after lawsuit", "protocol_upgrade") == "mixed"
    assert na.classify_sentiment("Committee meets tomorrow", "governance") == "neutral"


def test_rumor_detection() -> None:
    assert na.is_rumor("Exchange reportedly plans listing") is True
    assert na.is_rumor("Exchange confirms listing") is False


def test_entity_matching_disambiguation() -> None:
    assets = [
        {"id": 1, "symbol": "BTC", "name": "Bitcoin"},
        {"id": 2, "symbol": "OP", "name": "Optimism"},
        {"id": 3, "symbol": "ETH", "name": "Ethereum"},
    ]
    # Plain English "op" must never match the OP token
    assert na.match_assets("A new op-ed about markets", assets) == []
    # $OP tag matches
    matches = na.match_assets("Traders rotate into $OP today", assets)
    assert [m["asset_id"] for m in matches] == [2]
    assert matches[0]["relevance"] == 90
    # Full project name matches
    matches = na.match_assets("Optimism ships a governance update", assets)
    assert matches[0]["asset_id"] == 2 and matches[0]["relevance"] == 85
    # 3+ letter non-ambiguous symbol matches uppercase only
    assert na.match_assets("BTC breaks range", assets)[0]["asset_id"] == 1
    assert na.match_assets("the btc narrative", assets) == []  # lowercase plain symbol: no
    # Name match is case-insensitive
    assert na.match_assets("bitcoin miners expand", assets)[0]["asset_id"] == 1


def test_content_hash_normalizes() -> None:
    a = na.content_hash("Binance Lists TOKEN!", "CoinDesk")
    b = na.content_hash("binance lists token", "CoinDesk")
    c = na.content_hash("binance lists token", "OtherSource")
    assert a == b
    assert a != c


def test_score_event_rumor_cap() -> None:
    impact, confidence = na.score_event(
        "listing", sources_count=1, max_credibility=80, rumor=True, confirmed=False
    )
    assert confidence <= 45
    impact2, confidence2 = na.score_event(
        "listing", sources_count=3, max_credibility=80, rumor=False, confirmed=True
    )
    assert impact2 > impact
    assert confidence2 > confidence


def test_jaccard_similarity() -> None:
    a = na.title_tokens("Binance lists Solana staking token")
    b = na.title_tokens("Solana staking token gets Binance listing")
    assert na.jaccard(a, b) >= 0.55
    c = na.title_tokens("Fed raises interest rates again")
    assert na.jaccard(a, c) < 0.2
