"""Application configuration.

All settings load from environment variables (optionally via a local `.env` file).
Secrets are typed as ``SecretStr`` so accidental ``str()`` / logging prints a mask,
never the value. Startup validation fails fast with a clear message naming the
missing variable — never its value.
"""

from __future__ import annotations

from functools import lru_cache

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_CONFIG = SettingsConfigDict(
    env_file=".env",
    env_file_encoding="utf-8",
    extra="ignore",
    case_sensitive=False,
)


class AppSettings(BaseSettings):
    model_config = _ENV_CONFIG

    app_env: str = "development"
    app_name: str = "Crypto Intelligence Terminal"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    cors_allowed_origins: str = "http://localhost:3000"

    @property
    def is_development(self) -> bool:
        return self.app_env.strip().lower() == "development"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]


class DatabaseSettings(BaseSettings):
    model_config = _ENV_CONFIG

    database_url: str = (
        "postgresql://crypto_user:crypto_password@localhost:5432/crypto_terminal"
    )

    def _with_driver(self, driver: str) -> str:
        url = self.database_url
        if url.startswith("postgresql+"):
            # Strip any explicit driver, then re-apply the requested one.
            url = "postgresql://" + url.split("://", 1)[1]
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", f"postgresql+{driver}://", 1)
        # Non-postgres URLs (e.g. sqlite in tests) pass through untouched.
        return url

    @property
    def async_url(self) -> str:
        return self._with_driver("asyncpg")

    @property
    def sync_url(self) -> str:
        return self._with_driver("psycopg")


class RedisSettings(BaseSettings):
    model_config = _ENV_CONFIG

    redis_url: str = "redis://localhost:6379/0"


class AuthSettings(BaseSettings):
    model_config = _ENV_CONFIG

    auth_enabled: bool = True
    auth_token: SecretStr | None = None
    auth_min_token_length: int = 32


class SecuritySettings(BaseSettings):
    model_config = _ENV_CONFIG

    encrypt_secrets: bool = True
    secret_encryption_key: SecretStr | None = None


class AISettings(BaseSettings):
    """AI limits only. No AI client exists in Phase 1; the budget-gate code in
    Phase 8 reads configuration that already exists here."""

    model_config = _ENV_CONFIG

    ai_provider: str = "anthropic"
    ai_model: str = "claude-fable-5"
    ai_daily_budget_usd: float = 5.0
    ai_max_calls_per_hour: int = 20
    ai_max_tokens_per_call: int = 8000
    ai_auto_analysis_enabled: bool = False
    ai_deep_analysis_enabled: bool = True
    ai_smart_mode_enabled: bool = False
    ai_cache_ttl_minutes: int = 30
    # Rough cost estimates for budget accounting (USD per million tokens);
    # tune via env when pricing changes. Token counts are always exact.
    ai_input_cost_per_mtok: float = 3.0
    ai_output_cost_per_mtok: float = 15.0
    ai_input_cost_per_mtok: float = 3.0
    ai_output_cost_per_mtok: float = 15.0


class WorkerSettings(BaseSettings):
    model_config = _ENV_CONFIG

    worker_concurrency: int = 2
    heartbeat_interval_seconds: int = 300


class UniverseSettings(BaseSettings):
    """Asset-universe and sync-interval levers (decision #9: cost control via
    configurable universe size, timeframe coverage and frequency)."""

    model_config = _ENV_CONFIG

    default_asset_universe: str = "top_500"
    top_n_tier1: int = 100
    candle_timeframes_tier1: str = "15m,1h,4h,1d"
    candle_timeframes_tier2: str = "1h,4h,1d"
    initial_candle_history: int = 500
    market_sync_interval_minutes: int = 15
    candle_sync_interval_minutes: int = 15
    news_sync_interval_minutes: int = 30
    score_recalc_interval_minutes: int = 15
    alert_eval_interval_minutes: int = 5

    @property
    def tier1_timeframes(self) -> list[str]:
        return [t.strip() for t in self.candle_timeframes_tier1.split(",") if t.strip()]

    @property
    def tier2_timeframes(self) -> list[str]:
        return [t.strip() for t in self.candle_timeframes_tier2.split(",") if t.strip()]


class LiquiditySettings(BaseSettings):
    """Hard liquidity/volume filter thresholds.

    Consumed by the Scoring Engine (Phase 7) and Market Data Engine (Phase 2).
    See docs/liquidity_filter.md — these caps are deterministic and may never be
    overridden by AI output.
    """

    model_config = _ENV_CONFIG

    min_volume_24h_usd: float = 1_000_000
    min_volume_market_cap_ratio: float = 0.01
    min_liquidity_score_for_potential_setup: int = 60
    max_single_exchange_volume_share: float = 0.85
    require_major_exchange_for_potential_setup: bool = True


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    app: AppSettings = Field(default_factory=AppSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    auth: AuthSettings = Field(default_factory=AuthSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    ai: AISettings = Field(default_factory=AISettings)
    workers: WorkerSettings = Field(default_factory=WorkerSettings)
    universe: UniverseSettings = Field(default_factory=UniverseSettings)
    liquidity: LiquiditySettings = Field(default_factory=LiquiditySettings)

    startup_warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate(self) -> Settings:
        # AUTH_ENABLED=false is honored ONLY in development. Anywhere else,
        # auth is forcibly re-enabled and a warning is recorded.
        if not self.app.is_development and not self.auth.auth_enabled:
            self.auth.auth_enabled = True
            self.startup_warnings.append(
                "AUTH_ENABLED=false is only honored when APP_ENV=development. "
                "Authentication was forcibly enabled."
            )

        if self.auth.auth_enabled:
            token = self.auth.auth_token
            if token is None or len(token.get_secret_value()) < self.auth.auth_min_token_length:
                raise ValueError(
                    "AUTH_TOKEN must be set and at least "
                    f"{self.auth.auth_min_token_length} characters when AUTH_ENABLED=true. "
                    'Generate one with: python -c "import secrets; '
                    'print(secrets.token_urlsafe(48))"'
                )

        if self.security.encrypt_secrets:
            key = self.security.secret_encryption_key
            if key is None or not key.get_secret_value():
                raise ValueError(
                    "SECRET_ENCRYPTION_KEY must be set when ENCRYPT_SECRETS=true. "
                    'Generate one with: python -c "from cryptography.fernet import '
                    'Fernet; print(Fernet.generate_key().decode())"'
                )
            try:
                Fernet(key.get_secret_value().encode())
            except Exception as exc:
                raise ValueError(
                    "SECRET_ENCRYPTION_KEY is not a valid Fernet key. "
                    'Generate one with: python -c "from cryptography.fernet import '
                    'Fernet; print(Fernet.generate_key().decode())"'
                ) from exc

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
