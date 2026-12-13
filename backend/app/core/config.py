from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[3] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "My Code Judge"
    environment: str = "development"
    secret_key: str = "dev-only-secret-change-in-production-32bytes"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 720
    database_url: str = "sqlite:///./my_code_judge.db"
    redis_url: str = "memory://"
    execution_mode: str = "auto"
    rate_limit_submissions_per_minute: int = 15
    sandbox_timeout_seconds: int = 4
    sandbox_memory_mb: int = 128
    sandbox_max_output_bytes: int = 16384
    sandbox_docker_image: str = "my-code-judge-sandbox:latest"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> List[str]:
        """Split configured CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
