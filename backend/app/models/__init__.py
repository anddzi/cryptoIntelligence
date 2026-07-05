"""Import all models so Base.metadata knows every table (tests, Alembic)."""

from app.models.ai_analysis import AIAnalysis
from app.models.alert import Alert, AlertEvent
from app.models.asset import Asset, AssetProviderMapping
from app.models.asset_score import AssetScore
from app.models.candle import Candle
from app.models.integration import Integration
from app.models.integration_secret import IntegrationSecret
from app.models.job_run import JobRun
from app.models.market_ticker import MarketTicker
from app.models.news import (
    NewsArticle,
    NewsEvent,
    NewsEventArticle,
    NewsEventAsset,
)
from app.models.provider_usage import ProviderUsage
from app.models.technical import TechnicalIndicator, TechnicalScore
from app.models.watchlist_item import WatchlistItem

__all__ = [
    "AIAnalysis",
    "Alert",
    "AlertEvent",
    "Asset",
    "AssetProviderMapping",
    "AIAnalysis",
    "Alert",
    "AlertEvent",
    "AssetScore",
    "Candle",
    "Integration",
    "IntegrationSecret",
    "JobRun",
    "MarketTicker",
    "NewsArticle",
    "NewsEvent",
    "NewsEventArticle",
    "NewsEventAsset",
    "ProviderUsage",
    "TechnicalIndicator",
    "TechnicalScore",
    "WatchlistItem",
]
