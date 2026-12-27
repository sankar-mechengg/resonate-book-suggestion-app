import json
import logging
import secrets
import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import db, jobs, limits
from ..ai.router import AIUnavailable
from ..config import get_config
from ..recommender import NotEnoughBooks, describe_reader, find_books, router_runner
from ..security import Reader, settled_reader
from .conversations import own_conversation

log = logging.getLogger("resonate.books")
router = APIRouter(prefix="/api", tags=["recommendations"])

BOOKS_PER_SET = 5
_NOT_ENOUGH = (
    "We could not find books we were sure enough about this time. Tell the guide a little more"
    " and try again."
)
_UNEXPECTED = "Something went wrong while looking for your books. Please try again."


class Refine(BaseModel):
    feedback: str = Field(default="", max_length=500)


class Swap(BaseModel):
    reason: str = Field(min_length=1, max_length=300)


def _failure_text(error: Exception) -> str:
    if isinstance(error, NotEnoughBooks):
        return _NOT_ENOUGH
    if isinstance(error, AIUnavailable):
        return str(error)
    log.exception("Book search failed", exc_info=error)
    return _UNEXPECTED


def own_set(conn: sqlite3.Connection, set_id: str, user_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM recommendation_sets WHERE id=? AND user_id=?", (set_id, user_id)
    ).fetchone()
    if not row:
        raise HTTPException(404, "These books do not exist, or belong to someone else.")
    return row


def set_view(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    books = conn.execute(
        "SELECT id, data FROM recommended_books WHERE set_id=? AND active=1 ORDER BY position",
        (row["id"],),
    ).fetchall()
    saved = {
        r["book_key"]
        for r in conn.execute(
            "SELECT book_key FROM reading_list WHERE user_id=?", (row["user_id"],)
        )
    }
    swap = conn.execute(
        "SELECT book_id, status, error FROM swaps WHERE set_id=? ORDER BY created_at DESC LIMIT 1",
        (row["id"],),
    ).fetchone()
    share = conn.execute("SELECT token FROM share_links WHERE set_id=?", (row["id"],)).fetchone()
    title = conn.execute(
        "SELECT title FROM conversations WHERE id=?", (row["conversation_id"],)
    ).fetchone()
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "title": title["title"],
        "status": row["status"],
        "stage": row["stage"],
        "error": row["error"],
        "portrait": row["portrait"],
        "feedback": row["feedback"],
        "is_demo": bool(row["is_demo"]),
        "created_at": row["created_at"],
        "books": [
            {**(data := json.loads(b["data"])), "id": b["id"], "saved": data["key"] in saved}
            for b in books
        ],
        "swap": dict(swap) if swap else None,
        "share_token": share["token"] if share else None,
    }


def _already_known(conn: sqlite3.Connection, conversation_id: str, user_id: str):
    """Everything suggested in this conversation, plus the reader's own list."""
    rows = conn.execute(
        "SELECT b.data FROM recommended_books b JOIN recommendation_sets s ON s.id=b.set_id"
        " WHERE s.conversation_id=? UNION SELECT data FROM reading_list WHERE user_id=?",
        (conversation_id, user_id),
    ).fetchall()
    books = [json.loads(r["data"]) for r in rows]
    return list(dict.fromkeys((b["title"], b["author"]) for b in books))


async def _run_search(
    set_id: str, conversation_id: str, user_id: str, feedback: str, exclude, event: int
) -> None:
    def on_stage(stage: str) -> None:
        with db.write() as conn:
            conn.execute("UPDATE recommendation_sets SET stage=? WHERE id=?", (stage, set_id))

    try:
        note = ""
        if feedback:
            note = f"These are not the first suggestions. The reader now asks for: {feedback}"
        portrait, books = await find_books(
            describe_reader(conversation_id),
            router_runner(user_id),
            count=BOOKS_PER_SET,
            request_note=note,
            exclude=exclude,
            on_stage=on_stage,
        )
        with db.write() as conn:
            for position, book in enumerate(books, 1):
                conn.execute(
                    "INSERT INTO recommended_books (id, set_id, position, data, created_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (db.new_id(), set_id, position, db.dumps(book), db.now()),
                )
            conn.execute(
                "UPDATE recommendation_sets SET status='done', stage='done', portrait=?,"
                " finished_at=? WHERE id=?",
                (portrait, db.now(), set_id),
            )
    except Exception as error:  # noqa: BLE001 - a job must always end in a final state
        with db.write() as conn:
            conn.execute(
                "UPDATE recommendation_sets SET status='failed', error=?, finished_at=? WHERE id=?",
                (_failure_text(error), db.now(), set_id),
            )
        limits.refund(event)


@router.post("/conversations/{conversation_id}/recommendations", status_code=202)
async def start_search(
    conversation_id: str, body: Refine, reader: Reader = Depends(settled_reader)
):
    with db.write() as conn:
        conversation = own_conversation(conn, conversation_id, reader.id)
        if conversation["support_state"] == "active":
            raise HTTPException(409, "The books will wait. Please look at the support options first.")
        if not conn.execute(
            "SELECT 1 FROM messages WHERE conversation_id=? AND role='user'", (conversation_id,)
        ).fetchone():
            raise HTTPException(409, "Tell the guide a little more first.")
        running = conn.execute(
            "SELECT * FROM recommendation_sets WHERE conversation_id=? AND status='running'",
            (conversation_id,),
        ).fetchone()
        if running:
            return set_view(conn, running)
        event = limits.claim(conn, reader.id, "search")
        exclude = _already_known(conn, conversation_id, reader.id)
        set_id = db.new_id()
        feedback = body.feedback.strip()
        conn.execute(
            "INSERT INTO recommendation_sets (id, conversation_id, user_id, status, stage,"
            " feedback, is_demo, created_at) VALUES (?, ?, ?, 'running', 'searching', ?, ?, ?)",
            (
                set_id,
                conversation_id,
                reader.id,
                feedback or None,
                int(get_config().demo_mode),
                db.now(),
            ),
        )
        view = set_view(conn, own_set(conn, set_id, reader.id))
    jobs.start(_run_search(set_id, conversation_id, reader.id, feedback, exclude, event))
    return view


@router.get("/recommendations/{set_id}")
def get_set(set_id: str, reader: Reader = Depends(settled_reader)):
    with db.read() as conn:
        return set_view(conn, own_set(conn, set_id, reader.id))


async def _run_swap(
    swap_id: str, book: sqlite3.Row, conversation_id: str, user_id: str, reason: str, exclude, event
) -> None:
    old = json.loads(book["data"])
    try:
        _, books = await find_books(
            describe_reader(conversation_id),
            router_runner(user_id, prefix="swap-"),
            count=1,
            request_note=(
                f"The reader wants to replace \"{old['title']}\" by {old['author']}."
                f" Their reason: {reason}. Find one better book that respects this reason."
            ),
            exclude=exclude,
        )
        with db.write() as conn:
            conn.execute("UPDATE recommended_books SET active=0 WHERE id=?", (book["id"],))
            conn.execute(
                "INSERT INTO recommended_books (id, set_id, position, data, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (db.new_id(), book["set_id"], book["position"], db.dumps(books[0]), db.now()),
            )
            conn.execute(
                "UPDATE swaps SET status='done', finished_at=? WHERE id=?", (db.now(), swap_id)
            )
    except Exception as error:  # noqa: BLE001
        with db.write() as conn:
            conn.execute(
                "UPDATE swaps SET status='failed', error=?, finished_at=? WHERE id=?",
                (_failure_text(error), db.now(), swap_id),
            )
        limits.refund(event)


@router.post("/recommendations/{set_id}/books/{book_id}/swap", status_code=202)
async def swap_book(
    set_id: str, book_id: str, body: Swap, reader: Reader = Depends(settled_reader)
):
    with db.write() as conn:
        row = own_set(conn, set_id, reader.id)
        book = conn.execute(
            "SELECT * FROM recommended_books WHERE id=? AND set_id=? AND active=1",
            (book_id, set_id),
        ).fetchone()
        if not book:
            raise HTTPException(404, "This book has already been swapped.")
        if conn.execute(
            "SELECT 1 FROM swaps WHERE set_id=? AND status='running'", (set_id,)
        ).fetchone():
            raise HTTPException(409, "One swap at a time. The last one is still running.")
        event = limits.claim(conn, reader.id, "swap")
        exclude = _already_known(conn, row["conversation_id"], reader.id)
        swap_id = db.new_id()
        reason = body.reason.strip()
        conn.execute(
            "INSERT INTO swaps (id, set_id, book_id, reason, status, created_at)"
            " VALUES (?, ?, ?, ?, 'running', ?)",
            (swap_id, set_id, book_id, reason, db.now()),
        )
        view = set_view(conn, row)
    jobs.start(
        _run_swap(swap_id, book, row["conversation_id"], reader.id, reason, exclude, event)
    )
    return view


# --- sharing --------------------------------------------------------------------
@router.post("/recommendations/{set_id}/share")
def share(set_id: str, reader: Reader = Depends(settled_reader)):
    with db.write() as conn:
        row = own_set(conn, set_id, reader.id)
        if row["status"] != "done":
            raise HTTPException(409, "These books are not ready to share yet.")
        conn.execute(
            "INSERT INTO share_links (token, set_id, user_id, created_at) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(set_id) DO NOTHING",
            (secrets.token_urlsafe(16), set_id, reader.id, db.now()),
        )
        return set_view(conn, row)


@router.delete("/recommendations/{set_id}/share")
def stop_sharing(set_id: str, reader: Reader = Depends(settled_reader)):
    with db.write() as conn:
        row = own_set(conn, set_id, reader.id)
        conn.execute("DELETE FROM share_links WHERE set_id=?", (set_id,))
        return set_view(conn, row)


# Book facts only. Everything written about the reader stays private.
_PUBLIC = ("key", "title", "author", "year", "kind", "about", "cover_url", "catalogue_url")


@router.get("/shared/{token}")
def shared_books(token: str):
    with db.read() as conn:
        link = conn.execute("SELECT set_id FROM share_links WHERE token=?", (token,)).fetchone()
        if not link:
            raise HTTPException(404, "This link is no longer shared.")
        rows = conn.execute(
            "SELECT data FROM recommended_books WHERE set_id=? AND active=1 ORDER BY position",
            (link["set_id"],),
        ).fetchall()
    books = [json.loads(r["data"]) for r in rows]
    return {"books": [{k: b[k] for k in _PUBLIC} for b in books]}
