from __future__ import annotations

from app.integrations.rss_feed import DEFAULT_FEEDS, parse_feed_content

RSS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Test Feed</title>
<item>
  <title>Binance lists Solana staking token</title>
  <link>https://example.com/a1</link>
  <pubDate>Sat, 04 Jul 2026 10:00:00 GMT</pubDate>
  <description>Major exchange listing announced.</description>
</item>
<item>
  <title>  </title>
  <link>https://example.com/broken</link>
</item>
<item>
  <title>Ethereum upgrade goes live</title>
  <link>https://example.com/a2</link>
</item>
</channel></rss>"""


def test_parse_feed_content() -> None:
    articles = parse_feed_content(RSS_XML, "TestFeed", 77)
    assert len(articles) == 2  # empty-title entry dropped
    first = articles[0]
    assert first.title == "Binance lists Solana staking token"
    assert first.url == "https://example.com/a1"
    assert first.source_name == "TestFeed"
    assert first.credibility == 77
    assert first.published_at is not None and first.published_at.year == 2026
    assert articles[1].published_at is None  # missing date stays None


def test_default_feeds_have_credibility() -> None:
    assert all("url" in f and "credibility" in f for f in DEFAULT_FEEDS)
