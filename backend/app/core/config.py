"""
Application configuration settings.
"""
from pydantic_settings import BaseSettings
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "AI Dungeon Master - Pathfinder 1e"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database
    DATABASE_URL: str = "sqlite:///./data/aidm.db"

    # Security
    SECRET_KEY: str = "change-this-secret-key-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # OpenAI
    OPENAI_API_KEY: Optional[str] = None

    # Token Budget (Tier 1-2 limits)
    MINI_MODEL_DAILY_LIMIT: int = 2_500_000
    PREMIUM_MODEL_DAILY_LIMIT: int = 250_000

    # Redis (optional)
    REDIS_URL: Optional[str] = None

    # Voice Settings
    WHISPER_MODEL: str = "large-v3-turbo"
    TTS_MODEL: str = "resemble-ai/chatterbox-turbo"
    ENABLE_VOICE: bool = True

    # Feature Flags
    ENABLE_OFFLINE_MODE: bool = True

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
