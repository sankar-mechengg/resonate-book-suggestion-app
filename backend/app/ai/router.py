"""Chooses a model for each task, falls back when one fails, records usage."""

import asyncio
import json
import logging
import time
from collections.abc import Callable
from typing import Literal, TypeVar

import anthropic
import openai
from google.genai import errors as genai_errors

from .. import db
from ..config import get_config
from ..settings_store import ModelChoice, ai_settings, get_secret
from . import (
    anthropic_provider,
    catalog,
    demo_provider,
    gemini_provider,
    openai_provider,
    openrouter_provider,
)
from .base import ProviderError, Request, Result

log = logging.getLogger("resonate.ai")
T = TypeVar("T")
Role = Literal["chat", "search"]

_GENERATE = {
    "anthropic": anthropic_provider.generate,
    "openai": openai_provider.generate,
    "gemini": gemini_provider.generate,
    "openrouter": openrouter_provider.generate,
}
DEMO = ModelChoice(provider="openrouter", model="demo")


class AIUnavailable(Exception):
    """No configured model could answer. The message is safe to show readers."""


def describe_error(error: Exception) -> str:
    """Short text for the experimenter. Never includes request content or keys."""
    if isinstance(error, ProviderError):
        return str(error)
    if isinstance(error, (anthropic.APIStatusError, openai.APIStatusError)):
        body = error.body if isinstance(error.body, dict) else {}
        inner = body.get("error")
        detail = inner.get("message") if isinstance(inner, dict) else body.get("message")
        if error.status_code in (401, 403):
            detail = "The API key was not accepted."
        return f"HTTP {error.status_code}: {detail or type(error).__name__}"[:300]
    if isinstance(error, genai_errors.APIError):
        if error.code in (401, 403):
            return f"HTTP {error.code}: The API key was not accepted."
        return f"HTTP {error.code}: {error.message or error.status}"[:300]
    if isinstance(error, (anthropic.APITimeoutError, openai.APITimeoutError, TimeoutError)):
        return "The provider took too long to answer."
    if isinstance(error, (anthropic.APIConnectionError, openai.APIConnectionError)):
        return "Could not reach the provider."
    if isinstance(error, ValueError):
        return "The reply was not in the expected format."
    return type(error).__name__


def _record(
    task: str,
    choice: ModelChoice,
    index: int,
    user_id: str | None,
    started: float,
    result: Result | None,
    error: str | None,
) -> float:
    cost, basis = 0.0, "listed"
    model = result.model if result else choice.model
    if result:
        if result.cost_usd is not None:
            cost, basis = result.cost_usd, "reported"
        else:
            cost, basis = catalog.estimate(
                choice.provider,
                model,
                result.input_tokens,
                result.output_tokens,
                result.web_searches,
            )
    with db.write() as conn:
        # The reader may have deleted their account while the call was running.
        if user_id and not conn.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone():
            user_id = None
        conn.execute(
            "INSERT INTO ai_calls (created_at, user_id, task, provider, model, status, error,"
            " fallback_index, input_tokens, output_tokens, web_searches, cost_usd, cost_basis,"
            " latency_ms) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                db.now(),
                user_id,
                task,
                "demo" if choice is DEMO else choice.provider,
                model,
                "error" if error else "ok",
                error,
                index,
                result.input_tokens if result else 0,
                result.output_tokens if result else 0,
                result.web_searches if result else 0,
                cost,
                basis,
                int((time.monotonic() - started) * 1000),
            ),
        )
    return cost


async def run_one(
    choice: ModelChoice,
    request: Request,
    parse: Callable[[str], T],
    *,
    task: str,
    user_id: str | None = None,
    index: int = 0,
) -> tuple[T, Result, float]:
    """One call to one model. `parse` turns the text into the wanted value and
    raises ValueError if it cannot, which counts as a failure of this model."""
    started = time.monotonic()
    result: Result | None = None
    try:
        if choice is DEMO:
            result = await demo_provider.generate(choice.model, "", request)
        else:
            key = get_secret(choice.provider)
            if not key:
                raise ProviderError("No API key is set for this provider.")
            # SDK timeouts restart with every chunk of a stream; this one does not.
            # A long web search can resume several times, so it gets more room.
            limit = request.timeout * (3 if request.max_web_searches else 1 + request.retries)
            async with asyncio.timeout(limit):
                result = await _GENERATE[choice.provider](choice.model, key, request)
        value = parse(result.text)
    except Exception as error:
        text = describe_error(error)
        log.warning("%s via %s/%s failed: %s", task, choice.provider, choice.model, text)
        # result is set when the call was billed but its reply was unusable.
        _record(task, choice, index, user_id, started, result, text)
        raise
    cost = _record(task, choice, index, user_id, started, result, None)
    return value, result, cost


def choices_for(role: Role) -> list[ModelChoice]:
    if get_config().demo_mode:
        return [DEMO]
    settings = ai_settings()
    enabled = [c for c in getattr(settings, role) if c.enabled]
    if not settings.fallback_enabled:
        return enabled[:1]
    return [c for c in enabled if get_secret(c.provider)]


def is_configured() -> bool:
    return all(
        any(c is DEMO or get_secret(c.provider) for c in choices_for(role))
        for role in ("chat", "search")
    )


async def run(
    role: Role,
    request: Request,
    parse: Callable[[str], T],
    *,
    task: str,
    user_id: str | None = None,
) -> tuple[T, Result]:
    """Try the models for this role in the experimenter's order."""
    choices = choices_for(role)
    if not choices:
        raise AIUnavailable(
            "Resonate is not connected to an AI provider yet. Please tell whoever invited you."
        )
    for index, choice in enumerate(choices):
        try:
            value, result, _ = await run_one(
                choice, request, parse, task=task, user_id=user_id, index=index
            )
            return value, result
        except Exception:  # noqa: BLE001 - logged and recorded in run_one
            continue
    raise AIUnavailable("Resonate could not reach its AI guide just now. Please try again.")


def parse_json(text: str) -> dict:
    """Some models wrap JSON in a code fence even when given a schema."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object.")
    return value
