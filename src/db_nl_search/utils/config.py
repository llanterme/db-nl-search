"""Configuration management."""

import os
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database configuration
    database_url: str = Field(..., env="DATABASE_URL")
    query_timeout: int = Field(30, env="QUERY_TIMEOUT")
    max_rows_default: int = Field(100, env="MAX_ROWS_DEFAULT")
    max_rows_absolute: int = Field(10000, env="MAX_ROWS_ABSOLUTE")
    
    # LLM configuration
    openai_api_key: str = Field(..., env="OPENAI_API_KEY")
    llm_model: str = Field("gpt-4o-mini", env="LLM_MODEL")
    llm_max_tokens: int = Field(1000, env="LLM_MAX_TOKENS")
    llm_temperature: float = Field(0.1, env="LLM_TEMPERATURE")
    
    # Security settings
    max_query_length: int = Field(10000, env="MAX_QUERY_LENGTH")
    max_unions: int = Field(5, env="MAX_UNIONS")
    
    # API settings
    api_host: str = Field("0.0.0.0", env="API_HOST")
    api_port: int = Field(8000, env="API_PORT")
    api_reload: bool = Field(False, env="API_RELOAD")
    api_workers: int = Field(1, env="API_WORKERS")
    
    # Rate limiting
    rate_limit_requests: int = Field(100, env="RATE_LIMIT_REQUESTS")
    rate_limit_window: int = Field(3600, env="RATE_LIMIT_WINDOW")  # seconds
    
    # Logging
    log_level: str = Field("INFO", env="LOG_LEVEL")
    log_format: str = Field("json", env="LOG_FORMAT")  # json or console
    
    # CORS settings
    cors_origins: list[str] = Field(["*"], env="CORS_ORIGINS")
    cors_methods: list[str] = Field(["GET", "POST"], env="CORS_METHODS")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def get_settings() -> Settings:
    """Get application settings singleton."""
    return Settings()


def validate_settings(settings: Settings) -> None:
    """Validate critical settings."""
    if not settings.database_url:
        raise ValueError("DATABASE_URL is required")
    
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY is required")
    
    if settings.query_timeout <= 0:
        raise ValueError("QUERY_TIMEOUT must be positive")
    
    if settings.max_rows_absolute <= 0:
        raise ValueError("MAX_ROWS_ABSOLUTE must be positive")
    
    if settings.max_rows_default > settings.max_rows_absolute:
        raise ValueError("MAX_ROWS_DEFAULT cannot exceed MAX_ROWS_ABSOLUTE")