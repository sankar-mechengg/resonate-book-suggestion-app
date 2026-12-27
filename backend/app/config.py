"""Settings read from the environment (or backend/.env locally)."""

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    signup_secret_key: str = ""
    experimenter_username: str = ""
    experimenter_password: str = ""
    app_secret: str = ""

    anthropic_api_key: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""
    openrouter_api_key: str = ""
    google_books_api_key: str = ""

    environment: str = "development"
    demo_mode: bool = False
    data_dir: str = ""

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production" or bool(
            os.getenv("RAILWAY_ENVIRONMENT_NAME")
        )

    @property
    def database_path(self) -> Path:
        folder = self.data_dir or os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or REPO_DIR / "data"
        return Path(folder) / "resonate.db"

    @property
    def storage_is_temporary(self) -> bool:
        """On Railway without a volume, every deploy starts with an empty database."""
        return bool(os.getenv("RAILWAY_ENVIRONMENT_NAME")) and not os.getenv(
            "RAILWAY_VOLUME_MOUNT_PATH"
        )

    @property
    def migrations_dir(self) -> Path:
        return REPO_DIR / "database" / "migrations"


@lru_cache
def get_config() -> Config:
    return Config()
