"""Small SQLite helper: short-lived connections, explicit transactions."""

import json
import sqlite3
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from .config import get_config


def now() -> float:
    return time.time()


def new_id() -> str:
    return uuid.uuid4().hex


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(get_config().database_path, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


@contextmanager
def read() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def write() -> Iterator[sqlite3.Connection]:
    """A write transaction. Takes the write lock up front, so a check followed
    by an insert (daily limits, for example) cannot race another request."""
    conn = _connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def migrate() -> None:
    config = get_config()
    config.database_path.parent.mkdir(parents=True, exist_ok=True)
    conn = _connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at REAL)"
        )
        applied = {row["name"] for row in conn.execute("SELECT name FROM schema_migrations")}
        files = sorted(config.migrations_dir.glob("*.sql"))
        if not files:
            raise RuntimeError(f"No migrations found in {config.migrations_dir}")
        for file in files:
            if file.name in applied:
                continue
            # executescript commits on its own, so the transaction is in the script.
            script = file.read_text(encoding="utf-8")
            conn.executescript(
                f"BEGIN;\n{script}\n"
                f"INSERT INTO schema_migrations VALUES ('{file.name}', {now()});\nCOMMIT;"
            )
    finally:
        conn.close()


def fail_interrupted_jobs() -> None:
    """Background jobs live in memory; a restart ends them."""
    message = "The search was interrupted by a restart. Please try again."
    with write() as conn:
        for table in ("recommendation_sets", "swaps"):
            conn.execute(
                f"UPDATE {table} SET status='failed', error=?, finished_at=? WHERE status='running'",
                (message, now()),
            )
        conn.execute(
            "UPDATE comparisons SET status='done', finished_at=? WHERE status='running'", (now(),)
        )
