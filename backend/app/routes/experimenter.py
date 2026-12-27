"""The experimenter console API. Every route except login needs its session."""

import asyncio
import json
import logging
import secrets
import time

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import db, jobs
from ..ai import catalog
from ..ai import router as ai
from ..ai.base import Request as AIRequest
from ..ai.prompts import DEFAULT_PROMPTS, SAFETY_BOOKS, SAFETY_CHAT
from ..config import get_config
from ..recommender import NotEnoughBooks, find_books
from ..security import (
    EXPERIMENTER_COOKIE,
    check_attempts,
    client_ip,
    close_session,
    current_experimenter,
    hash_password,
    open_session,
    record_attempt,
    same_text,
)
from ..settings_store import (
    PROVIDERS,
    AISettings,
    LimitSettings,
    ModelChoice,
    Provider,
    SecretName,
    ai_settings,
    clear_secret,
    get_prompt,
    limit_settings,
    save_ai_settings,
    save_limit_settings,
    secret_status,
    set_secret,
)
from .conversations import conversation_view

log = logging.getLogger("resonate.console")
public = APIRouter(prefix="/api/experimenter", tags=["experimenter"])
private = APIRouter(
    prefix="/api/experimenter", tags=["experimenter"], dependencies=[Depends(current_experimenter)]
)


# --- login ------------------------------------------------------------------------
class LogIn(BaseModel):
    username: str = Field(max_length=200)
    password: str = Field(max_length=200)


@public.post("/login", status_code=204)
def log_in(body: LogIn, request: Request, response: Response):
    bucket = f"console:{client_ip(request)}"
    check_attempts(bucket, 8, 900)
    check_attempts("console:all", 60, 900)
    config = get_config()
    if not (config.experimenter_username and config.experimenter_password):
        raise HTTPException(
            503, "Set EXPERIMENTER_USERNAME and EXPERIMENTER_PASSWORD on the backend first."
        )
    name_ok = same_text(body.username, config.experimenter_username)
    password_ok = same_text(body.password, config.experimenter_password)
    if not (name_ok and password_ok):
        record_attempt(bucket, "console:all")
        raise HTTPException(401, "That username and password do not match.")
    open_session(response, "experimenter")


@public.post("/logout", status_code=204)
def log_out(response: Response, resonate_console: str | None = Cookie(default=None)):
    close_session(response, EXPERIMENTER_COOKIE, resonate_console)


# --- models, limits ------------------------------------------------------------------
@private.get("/settings")
def get_settings():
    return {
        "ai": ai_settings(),
        "limits": limit_settings(),
        "keys": [secret_status(name) for name in (*PROVIDERS, "signup")],
        "can_save_keys": bool(get_config().app_secret),
        "demo": get_config().demo_mode,
        "storage_is_temporary": get_config().storage_is_temporary,
        "suggested_models": {p: list(models) for p, models in catalog.PRICES.items()},
        "prices": catalog.PRICES,
    }


@private.put("/settings/ai")
def put_ai(body: AISettings):
    if not any(c.enabled for c in body.chat) or not any(c.enabled for c in body.search):
        raise HTTPException(400, "Keep at least one model switched on for each task.")
    save_ai_settings(body)
    return body


@private.put("/settings/limits")
def put_limits(body: LimitSettings):
    save_limit_settings(body)
    return body


# --- keys ------------------------------------------------------------------------------
class SecretValue(BaseModel):
    value: str = Field(min_length=6, max_length=400)


@private.put("/keys/{name}")
def put_key(name: SecretName, body: SecretValue):
    value = body.value.strip()
    if len(value) < 6 or any(c.isspace() for c in value):
        raise HTTPException(400, "Keys need at least 6 characters and no spaces.")
    set_secret(name, value)
    return secret_status(name)


@private.delete("/keys/{name}")
def delete_key(name: SecretName):
    clear_secret(name)
    return secret_status(name)


class TestModel(BaseModel):
    provider: Provider
    model: str = Field(min_length=1, max_length=120)


@private.post("/test-model")
async def test_model(body: TestModel):
    """One tiny real call, to check the key and the model name."""
    choice = ModelChoice(provider=body.provider, model=body.model)
    request = AIRequest(
        system="Reply with one short friendly sentence.",
        messages=[{"role": "user", "content": "Say hello to Resonate."}],
        max_tokens=2000,
        effort="low",
        timeout=60,
        retries=0,
    )
    started = time.monotonic()
    try:
        reply, _, cost = await ai.run_one(choice, request, str.strip, task="test")
    except Exception as error:  # noqa: BLE001
        return {"ok": False, "message": ai.describe_error(error)}
    return {
        "ok": True,
        "message": reply[:200],
        "latency_ms": int((time.monotonic() - started) * 1000),
        "cost_usd": cost,
    }


# --- prompts ----------------------------------------------------------------------------
class PromptBody(BaseModel):
    body: str = Field(min_length=20, max_length=20_000)


def _check_prompt(name: str) -> None:
    if name not in DEFAULT_PROMPTS:
        raise HTTPException(404, "There is no prompt with this name.")


@private.get("/prompts")
def list_prompts():
    with db.read() as conn:
        rows = conn.execute(
            "SELECT id, name, body, active, created_at FROM prompt_versions ORDER BY id DESC"
        ).fetchall()
    return [
        {
            "name": name,
            "body": get_prompt(name),
            "default": default,
            "fixed_rules": (SAFETY_CHAT if name == "conversation" else SAFETY_BOOKS).strip(),
            "versions": [
                {**dict(r), "active": bool(r["active"])} for r in rows if r["name"] == name
            ],
        }
        for name, default in DEFAULT_PROMPTS.items()
    ]


@private.post("/prompts/{name}", status_code=201)
def save_prompt(name: str, body: PromptBody):
    _check_prompt(name)
    with db.write() as conn:
        conn.execute("UPDATE prompt_versions SET active=0 WHERE name=?", (name,))
        conn.execute(
            "INSERT INTO prompt_versions (name, body, active, created_at) VALUES (?, ?, 1, ?)",
            (name, body.body.strip() + "\n", db.now()),
        )
    return {"ok": True}


@private.post("/prompts/{name}/versions/{version_id}/activate")
def activate_prompt(name: str, version_id: int):
    _check_prompt(name)
    with db.write() as conn:
        if not conn.execute(
            "SELECT 1 FROM prompt_versions WHERE id=? AND name=?", (version_id, name)
        ).fetchone():
            raise HTTPException(404, "That version no longer exists.")
        conn.execute("UPDATE prompt_versions SET active=(id=?) WHERE name=?", (version_id, name))
    return {"ok": True}


@private.post("/prompts/{name}/reset")
def reset_prompt(name: str):
    _check_prompt(name)
    with db.write() as conn:
        conn.execute("UPDATE prompt_versions SET active=0 WHERE name=?", (name,))
    return {"ok": True}


# --- usage --------------------------------------------------------------------------------
@private.get("/usage")
def usage(days: int = 7):
    days = max(1, min(90, days))
    since = db.now() - days * 86400
    totals = (
        "COUNT(*) AS calls, COALESCE(SUM(status='error'),0) AS errors,"
        " COALESCE(SUM(status='ok' AND fallback_index>0),0) AS fallbacks,"
        " COALESCE(SUM(input_tokens),0) AS input_tokens,"
        " COALESCE(SUM(output_tokens),0) AS output_tokens,"
        " COALESCE(SUM(web_searches),0) AS web_searches,"
        " COALESCE(SUM(cost_usd),0) AS cost_usd,"
        " COALESCE(AVG(CASE WHEN status='ok' THEN latency_ms END),0) AS avg_latency_ms"
    )
    with db.read() as conn:

        def rows(sql: str, *args) -> list[dict]:
            return [dict(r) for r in conn.execute(sql, args)]

        return {
            "days": days,
            "totals": rows(f"SELECT {totals} FROM ai_calls WHERE created_at>?", since)[0],
            "by_model": rows(
                f"SELECT provider, model, {totals} FROM ai_calls WHERE created_at>?"
                " GROUP BY provider, model ORDER BY cost_usd DESC, calls DESC",
                since,
            ),
            "by_day": rows(
                "SELECT date(created_at,'unixepoch') AS day, COUNT(*) AS calls,"
                " SUM(cost_usd) AS cost_usd FROM ai_calls WHERE created_at>?"
                " GROUP BY day ORDER BY day",
                since,
            ),
            "activity": rows(
                "SELECT (SELECT COUNT(*) FROM users) AS readers,"
                " (SELECT COUNT(*) FROM usage_events WHERE kind='message' AND created_at>?)"
                " AS messages,"
                " (SELECT COUNT(*) FROM usage_events WHERE kind='search' AND created_at>?)"
                " AS searches,"
                " (SELECT COUNT(*) FROM usage_events WHERE kind='swap' AND created_at>?) AS swaps",
                since,
                since,
                since,
            )[0],
            "recent": rows(
                "SELECT a.*, u.name AS reader FROM ai_calls a LEFT JOIN users u ON u.id=a.user_id"
                " WHERE a.created_at>? ORDER BY a.id DESC LIMIT 100",
                since,
            ),
        }


# --- readers -----------------------------------------------------------------------------
@private.get("/readers")
def list_readers():
    with db.read() as conn:
        rows = conn.execute(
            "SELECT u.id, u.name, u.email, u.disabled, u.created_at, u.last_seen_at,"
            " (SELECT COUNT(*) FROM conversations c WHERE c.user_id=u.id) AS conversations,"
            " (SELECT COUNT(*) FROM recommendation_sets s WHERE s.user_id=u.id"
            "   AND s.status='done') AS searches,"
            " (SELECT COALESCE(SUM(cost_usd),0) FROM ai_calls a WHERE a.user_id=u.id) AS cost_usd"
            " FROM users u ORDER BY u.created_at DESC"
        ).fetchall()
    return [{**dict(r), "disabled": bool(r["disabled"])} for r in rows]


@private.get("/readers/{user_id}/conversations")
def reader_conversations(user_id: str):
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM conversations WHERE user_id=? ORDER BY updated_at DESC", (user_id,)
        ).fetchall()
        result = []
        for row in rows:
            sets = conn.execute(
                "SELECT id, status, portrait, feedback, error, created_at"
                " FROM recommendation_sets WHERE conversation_id=? ORDER BY created_at",
                (row["id"],),
            ).fetchall()
            result.append(
                {
                    **conversation_view(conn, row),
                    "sets": [
                        {
                            **dict(s),
                            "books": [
                                {
                                    **{
                                        k: (book := json.loads(b["data"]))[k]
                                        for k in ("title", "author", "match", "relevance")
                                    },
                                    "swapped": not b["active"],
                                }
                                for b in conn.execute(
                                    "SELECT data, active FROM recommended_books WHERE set_id=?"
                                    " ORDER BY position, created_at",
                                    (s["id"],),
                                )
                            ],
                        }
                        for s in sets
                    ],
                }
            )
    return result


class ReaderAccess(BaseModel):
    disabled: bool


@private.patch("/readers/{user_id}")
def set_reader_access(user_id: str, body: ReaderAccess):
    with db.write() as conn:
        changed = conn.execute(
            "UPDATE users SET disabled=? WHERE id=?", (body.disabled, user_id)
        ).rowcount
        if body.disabled:
            conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    if not changed:
        raise HTTPException(404, "This reader no longer exists.")
    return {"ok": True}


@private.post("/readers/{user_id}/reset-password")
def reset_password(user_id: str):
    """A temporary password, shown once. The reader must replace it."""
    temporary = "-".join(secrets.token_hex(2) for _ in range(4))
    password_hash = hash_password(temporary)
    with db.write() as conn:
        changed = conn.execute(
            "UPDATE users SET password_hash=?, must_change_password=1 WHERE id=?",
            (password_hash, user_id),
        ).rowcount
        conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    if not changed:
        raise HTTPException(404, "This reader no longer exists.")
    return {"temporary_password": temporary}


# --- side-by-side model test ---------------------------------------------------------------
class Compare(BaseModel):
    profile: str = Field(min_length=40, max_length=6000)
    models: list[TestModel] = Field(min_length=1, max_length=4)


async def _compare_one(index: int, comparison_id: str, profile: str, target: TestModel) -> None:
    choice = ai.DEMO if get_config().demo_mode else ModelChoice(**target.model_dump())
    started = time.monotonic()
    spent = 0.0

    async def runner(request, parse, task):
        nonlocal spent
        value, result, cost = await ai.run_one(choice, request, parse, task=f"compare-{task}")
        spent += cost
        return value, result

    outcome: dict
    try:
        portrait, books = await find_books(profile, runner)
        outcome = {"status": "done", "portrait": portrait, "books": books}
    except NotEnoughBooks:
        outcome = {"status": "failed", "error": "None of the suggested books could be verified."}
    except Exception as error:  # noqa: BLE001
        outcome = {"status": "failed", "error": ai.describe_error(error)}
    outcome |= {"cost_usd": spent, "latency_ms": int((time.monotonic() - started) * 1000)}

    with db.write() as conn:
        row = conn.execute(
            "SELECT results FROM comparisons WHERE id=?", (comparison_id,)
        ).fetchone()
        results = json.loads(row["results"])
        results[index] |= outcome
        conn.execute(
            "UPDATE comparisons SET results=? WHERE id=?", (db.dumps(results), comparison_id)
        )


async def _run_comparison(comparison_id: str, body: Compare) -> None:
    profile = f"WHAT THE READER SHARED\n{body.profile.strip()}"
    try:
        await asyncio.gather(
            *(_compare_one(i, comparison_id, profile, m) for i, m in enumerate(body.models))
        )
    finally:
        with db.write() as conn:
            conn.execute(
                "UPDATE comparisons SET status='done', finished_at=? WHERE id=?",
                (db.now(), comparison_id),
            )


def _comparison_view(row) -> dict:
    return {**dict(row), "results": json.loads(row["results"])}


@private.post("/comparisons", status_code=202)
async def start_comparison(body: Compare):
    comparison_id = db.new_id()
    results = [{**m.model_dump(), "status": "running"} for m in body.models]
    with db.write() as conn:
        if conn.execute("SELECT 1 FROM comparisons WHERE status='running'").fetchone():
            raise HTTPException(409, "A comparison is already running.")
        conn.execute(
            "INSERT INTO comparisons (id, profile, status, results, created_at)"
            " VALUES (?, ?, 'running', ?, ?)",
            (comparison_id, body.profile.strip(), db.dumps(results), db.now()),
        )
        row = conn.execute("SELECT * FROM comparisons WHERE id=?", (comparison_id,)).fetchone()
    jobs.start(_run_comparison(comparison_id, body))
    return _comparison_view(row)


@private.get("/comparisons")
def list_comparisons():
    with db.read() as conn:
        rows = conn.execute("SELECT * FROM comparisons ORDER BY created_at DESC LIMIT 20")
        return [_comparison_view(r) for r in rows]


@private.get("/comparisons/{comparison_id}")
def get_comparison(comparison_id: str):
    with db.read() as conn:
        row = conn.execute("SELECT * FROM comparisons WHERE id=?", (comparison_id,)).fetchone()
    if not row:
        raise HTTPException(404, "This comparison no longer exists.")
    return _comparison_view(row)


router = APIRouter()
router.include_router(public)
router.include_router(private)
