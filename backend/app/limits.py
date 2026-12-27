"""Daily limits, counted over a rolling 24 hours."""

import sqlite3

from fastapi import HTTPException

from . import db
from .settings_store import limit_settings

DAY = 86400
_LABEL = {"message": "messages", "search": "book searches", "swap": "book swaps"}


def _count(conn: sqlite3.Connection, kind: str, user_id: str | None = None) -> int:
    sql = "SELECT COUNT(*) FROM usage_events WHERE kind=? AND created_at>?"
    args: list = [kind, db.now() - DAY]
    if user_id:
        sql += " AND user_id=?"
        args.append(user_id)
    return conn.execute(sql, args).fetchone()[0]


def _spend(conn: sqlite3.Connection) -> float:
    return conn.execute(
        "SELECT COALESCE(SUM(cost_usd), 0) FROM ai_calls WHERE created_at>?", (db.now() - DAY,)
    ).fetchone()[0]


def claim(conn: sqlite3.Connection, user_id: str, kind: str) -> int:
    """Check the limits and count one use. Call inside db.write().

    Returns the event id, so it can be given back if the AI call fails."""
    limits = limit_settings()
    allowed = {
        "message": limits.messages_per_reader,
        "search": limits.searches_per_reader,
        "swap": limits.swaps_per_reader,
    }[kind]
    if _count(conn, kind, user_id) >= allowed:
        raise HTTPException(
            429,
            f"You have used your {allowed} {_LABEL[kind]} for today."
            " Everything you have written is saved, so you can pick this up tomorrow.",
        )
    over_total = kind == "search" and _count(conn, "search") >= limits.searches_total
    if over_total or _spend(conn) >= limits.spend_total_usd:
        raise HTTPException(
            429, "Resonate has reached its overall limit for today. Please come back tomorrow."
        )
    cursor = conn.execute(
        "INSERT INTO usage_events (user_id, kind, created_at) VALUES (?, ?, ?)",
        (user_id, kind, db.now()),
    )
    return cursor.lastrowid


def refund(event_id: int) -> None:
    with db.write() as conn:
        conn.execute("DELETE FROM usage_events WHERE id=?", (event_id,))


def remaining(user_id: str) -> dict:
    limits = limit_settings()
    with db.read() as conn:
        return {
            "messages": max(0, limits.messages_per_reader - _count(conn, "message", user_id)),
            "searches": max(0, limits.searches_per_reader - _count(conn, "search", user_id)),
            "swaps": max(0, limits.swaps_per_reader - _count(conn, "swap", user_id)),
        }
