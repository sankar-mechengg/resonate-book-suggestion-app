"""Everything the experimenter can change at runtime."""

import json
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from . import db
from .ai.prompts import DEFAULT_PROMPTS
from .config import get_config
from .security import decrypt, encrypt

Provider = Literal["anthropic", "openai", "gemini", "openrouter"]
PROVIDERS: tuple[Provider, ...] = ("anthropic", "openai", "gemini", "openrouter")
SecretName = Literal["anthropic", "openai", "gemini", "openrouter", "signup"]


class ModelChoice(BaseModel):
    provider: Provider
    model: str = Field(min_length=1, max_length=120)
    enabled: bool = True

    @field_validator("model")
    @classmethod
    def tidy(cls, value: str) -> str:
        value = value.strip()
        if not value or any(c.isspace() for c in value):
            raise ValueError("Model names cannot contain spaces.")
        return value


def _default_chat() -> list[ModelChoice]:
    return [
        ModelChoice(provider="anthropic", model="claude-opus-5-6"),
        ModelChoice(provider="openai", model="gpt-6.2-sol"),
        ModelChoice(provider="gemini", model="gemini-3.8-flash"),
        ModelChoice(provider="openrouter", model="anthropic/claude-sonnet-5.6"),
    ]


def _default_search() -> list[ModelChoice]:
    return [
        ModelChoice(provider="anthropic", model="claude-opus-5-6"),
        ModelChoice(provider="openai", model="gpt-6.2-sol"),
        ModelChoice(provider="gemini", model="gemini-4-neon"),
        ModelChoice(provider="openrouter", model="anthropic/claude-sonnet-5.6"),
    ]


class AISettings(BaseModel):
    """Each list is tried top to bottom. With fallback off, only the first
    enabled entry is used."""

    fallback_enabled: bool = True
    chat: list[ModelChoice] = Field(default_factory=_default_chat, min_length=1, max_length=12)
    search: list[ModelChoice] = Field(default_factory=_default_search, min_length=1, max_length=12)
    max_web_searches: int = Field(default=6, ge=1, le=20)


class LimitSettings(BaseModel):
    """All limits cover a rolling 24 hours."""

    messages_per_reader: int = Field(default=60, ge=0, le=10_000)
    searches_per_reader: int = Field(default=3, ge=0, le=1_000)
    swaps_per_reader: int = Field(default=10, ge=0, le=1_000)
    searches_total: int = Field(default=50, ge=0, le=100_000)
    spend_total_usd: float = Field(default=20, ge=0, le=100_000)


def _load(key: str) -> dict:
    with db.read() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else {}


def _save(key: str, value: BaseModel) -> None:
    with db.write() as conn:
        conn.execute(
            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, value.model_dump_json(), db.now()),
        )


def ai_settings() -> AISettings:
    return AISettings.model_validate(_load("ai"))


def save_ai_settings(value: AISettings) -> None:
    _save("ai", value)


def limit_settings() -> LimitSettings:
    return LimitSettings.model_validate(_load("limits"))


def save_limit_settings(value: LimitSettings) -> None:
    _save("limits", value)


# --- keys: console override first, environment second -------------------------
def _env_secret(name: SecretName) -> str:
    config = get_config()
    return {
        "anthropic": config.anthropic_api_key,
        "openai": config.openai_api_key,
        "gemini": config.gemini_api_key,
        "openrouter": config.openrouter_api_key,
        "signup": config.signup_secret_key,
    }[name].strip()


def _console_secret(name: SecretName) -> tuple[bool, str | None]:
    """(is an override saved, its value or None if it cannot be decrypted)"""
    with db.read() as conn:
        row = conn.execute("SELECT ciphertext FROM secrets WHERE key=?", (name,)).fetchone()
    return (True, decrypt(row["ciphertext"])) if row else (False, None)


def get_secret(name: SecretName) -> str:
    saved, value = _console_secret(name)
    if value:
        return value
    if saved and name == "signup":
        # An unreadable sign-up override must not silently revive an older key
        # that the experimenter meant to replace.
        return ""
    return _env_secret(name)


def set_secret(name: SecretName, value: str) -> None:
    ciphertext = encrypt(value)
    with db.write() as conn:
        conn.execute(
            "INSERT INTO secrets (key, ciphertext, updated_at) VALUES (?, ?, ?)"
            " ON CONFLICT(key) DO UPDATE SET ciphertext=excluded.ciphertext,"
            " updated_at=excluded.updated_at",
            (name, ciphertext, db.now()),
        )


def clear_secret(name: SecretName) -> None:
    with db.write() as conn:
        conn.execute("DELETE FROM secrets WHERE key=?", (name,))


def secret_status(name: SecretName) -> dict:
    saved, value = _console_secret(name)
    env = _env_secret(name)
    active = get_secret(name)
    source = "console" if value else "unreadable" if saved else "environment" if env else "none"
    hint = f"…{active[-4:]}" if len(active) >= 12 else ""
    return {"name": name, "source": source, "hint": hint, "in_environment": bool(env)}


# --- prompts -----------------------------------------------------------------
def get_prompt(name: str) -> str:
    with db.read() as conn:
        row = conn.execute(
            "SELECT body FROM prompt_versions WHERE name=? AND active=1", (name,)
        ).fetchone()
    return row["body"] if row else DEFAULT_PROMPTS[name]
