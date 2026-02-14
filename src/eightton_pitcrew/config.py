"""Pitcrew configuration."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "Eightton Pitcrew"
    app_version: str = "0.1.0"
    debug: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = 8080

    # Git
    github_token: str = Field(default="")
    workspace_dir: str = Field(default="/workspace")

    # Pytest
    pytest_timeout: int = Field(default=120, description="pytest 실행 타임아웃 (초)")


settings = Settings()
