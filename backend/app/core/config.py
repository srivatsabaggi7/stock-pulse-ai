"""Centralized configuration via pydantic-settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "StockPulse AI"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = "postgresql+psycopg://stockpulse:stockpulse@localhost:5432/stockpulse"
    allow_sqlite_fallback: bool = True
    sqlite_url: str = "sqlite+aiosqlite:///./data/stockpulse_local.db"

    # TimesFM 3.0
    timesfm_checkpoint: str = "google/timesfm-3.0-pytorch"
    timesfm_enable_model: bool = False
    timesfm_device: str = "cpu"
    default_forecast_horizon_hrs: int = 24
    default_context_hrs: int = 168

    # Open-Meteo
    open_meteo_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_timeout_secs: float = 6.0
    bengaluru_lat: float = 12.9716
    bengaluru_lon: float = 77.5946

    # Policy Gate (HITL Interrupt Triggers)
    hitl_po_threshold_inr: float = 50000.0
    hitl_spoilage_threshold_pct: float = 15.0

    # CORS
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
