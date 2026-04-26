"""
Application-wide configuration using pydantic-settings.
Reads from environment variables and .env files.
"""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the entire application."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    APP_NAME: str = "AI Financial Audit System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    DASHBOARD_PORT: int = 8501

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://admin:changeme123@localhost:5432/audit_system"
    DATABASE_URL_SYNC: str = "postgresql://admin:changeme123@localhost:5432/audit_system"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 40

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # JWT
    JWT_SECRET_KEY: str = "change-this-to-a-random-64-char-string"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_HOURS: int = 24
    JWT_REFRESH_EXPIRATION_DAYS: int = 7

    # Admin
    ADMIN_EMAIL: str = "admin@auditsystem.com"
    ADMIN_PASSWORD: str = "Admin@123456"
    ADMIN_FULL_NAME: str = "System Administrator"

    # Email
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "noreply@auditsystem.com"

    # ML Model
    MODEL_SAVE_PATH: str = "./data/models"
    DEFAULT_CONTAMINATION: float = 0.05
    TRAIN_TEST_SPLIT_RATIO: float = 0.8

    # Alerts
    ALERT_EMAIL_ENABLED: bool = False
    ALERT_SLACK_WEBHOOK_URL: str = ""
    ALERT_WEBHOOK_ENABLED: bool = False

    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_PER_HOUR: int = 1000

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE_PATH: str = "./logs"

    # Feature Flags
    ENABLE_REAL_TIME_STREAMING: bool = True
    ENABLE_AUDIT_SCHEDULER: bool = True
    ENABLE_AUTO_MODEL_RETRAIN: bool = True


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
