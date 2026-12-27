import asyncio
import json
import logging
import sqlite3
from collections import defaultdict
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import db, limits, safety
from ..ai import router as ai
from ..ai.base import Request
from ..ai.prompts import CHAT_SCHEMA, SAFETY_CHAT
from ..recommender import describe_intake
from ..security import Reader, settled_reader
from ..settings_store import get_prompt

log = logging.getLogger("resonate.chat")
router = APIRouter(prefix="/api/conversations", tags=["conversations"])

MAX_READER_MESSAGES = 40
# After this many replies the search is offered even if the guide has not said so.
READY_AFTER = 8

_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

Choice = Field(min_length=1, max_length=80)


class Intake(BaseModel):
    life_stage: str = Choice
    happening: list[str] = Field(min_length=1, max_length=4)
    feelings: list[str] = Field(min_length=1, max_length=4)
    hopes: list[str] = Field(min_length=1, max_length=3)
    book_kind: str = Choice
    note: str = Field(default="", max_length=1500)

    def model_post_init(self, _context) -> None:
        if any(len(x) > 80 for x in self.happening + self.feelings + self.hopes):
            raise ValueError("An answer is too long.")


class NewMessage(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class ChatReply(BaseModel):
    reply: str = Field(min_length=1)
    quick_replies: list[str]
    ready: bool
    distress: Literal["none", "elevated", "crisis"]
    title: str


def _parse_reply(text: str) -> ChatReply:
    return ChatReply.model_validate(ai.parse_json(text))


def own_conversation(conn: sqlite3.Connection, conversation_id: str, user_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM conversations WHERE id=? AND user_id=?", (conversation_id, user_id)
    ).fetchone()
    if not row:
        raise HTTPException(404, "This conversation does not exist, or belongs to someone else.")
    return row


def conversation_view(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    messages = conn.execute(
        "SELECT id, role, content, quick_replies, created_at FROM messages"
        " WHERE conversation_id=? ORDER BY id",
        (row["id"],),
    ).fetchall()
    latest = conn.execute(
        "SELECT id, status FROM recommendation_sets WHERE conversation_id=?"
        " ORDER BY created_at DESC LIMIT 1",
        (row["id"],),
    ).fetchone()
    replies = sum(m["role"] == "user" for m in messages)
    return {
        "id": row["id"],
        "title": row["title"],
        "intake": json.loads(row["intake"]),
        "ready": bool(row["ready"]) or replies >= READY_AFTER,
        "can_search": replies >= 1 and row["support_state"] != "active",
        "is_full": replies >= MAX_READER_MESSAGES,
        "support_state": row["support_state"],
        "created_at": row["created_at"],
        "messages": [
            {
                "id": m["id"],
                "role": m["role"],
                "content": m["content"],
                "quick_replies": json.loads(m["quick_replies"]),
                "created_at": m["created_at"],
            }
            for m in messages
        ],
        "latest_set": dict(latest) if latest else None,
    }


async def _ask_guide(
    intake: dict, history: list[dict[str, str]], support_state: str, user_id: str
) -> ChatReply:
    system = get_prompt("conversation") + SAFETY_CHAT
    if support_state == "acknowledged":
        system += (
            "\nThe reader has seen the support contacts and chosen to carry on. Judge distress"
            " from their latest message only, and stay gentle.\n"
        )
    opening = f"I have just answered the opening questions.\n{describe_intake(intake)}"
    reply, _ = await ai.run(
        "chat",
        Request(
            system=system,
            messages=[{"role": "user", "content": opening}, *history],
            schema=CHAT_SCHEMA,
            max_tokens=8000,
            effort="low",
            # The reader is waiting, and the web proxy gives up after two
            # minutes: move on to the next provider early instead.
            timeout=35,
            retries=0,
        ),
        _parse_reply,
        task="chat",
        user_id=user_id,
    )
    return reply


def _save_reply(conn: sqlite3.Connection, conversation_id: str, reply: ChatReply) -> None:
    quick = [q.strip()[:80] for q in reply.quick_replies if q.strip()][:4]
    conn.execute(
        "INSERT INTO messages (conversation_id, role, content, quick_replies, created_at)"
        " VALUES (?, 'assistant', ?, ?, ?)",
        (conversation_id, reply.reply.strip(), db.dumps(quick), db.now()),
    )
    crisis = reply.distress == "crisis"
    conn.execute(
        "UPDATE conversations SET ready = MAX(ready, ?), updated_at=?, title=?,"
        " support_state = CASE WHEN ? THEN 'active' ELSE support_state END WHERE id=?",
        (
            int(reply.ready and not crisis),
            db.now(),
            reply.title.strip()[:80] or "Untitled chapter",
            crisis,
            conversation_id,
        ),
    )


def _caring_reply(title: str) -> ChatReply:
    return ChatReply(
        reply=safety.CARING_REPLY, quick_replies=[], ready=False, distress="crisis", title=title
    )


def _ensure_care(reply: ChatReply) -> ChatReply:
    """The keyword check found a crisis. If the AI saw nothing wrong, its reply
    may cheerfully talk about books, so it is replaced."""
    if reply.distress == "none":
        return _caring_reply(reply.title)
    return reply.model_copy(update={"distress": "crisis"})


@router.get("")
def list_conversations(reader: Reader = Depends(settled_reader)):
    with db.read() as conn:
        rows = conn.execute(
            "SELECT c.id, c.title, c.updated_at, (SELECT s.id FROM recommendation_sets s"
            " WHERE s.conversation_id=c.id AND s.status='done'"
            " ORDER BY s.created_at DESC LIMIT 1) AS set_id"
            " FROM conversations c WHERE c.user_id=? ORDER BY c.updated_at DESC LIMIT 200",
            (reader.id,),
        ).fetchall()
        result = []
        for row in rows:
            covers = conn.execute(
                "SELECT data FROM recommended_books WHERE set_id=? AND active=1 ORDER BY position",
                (row["set_id"],),
            ).fetchall()
            books = [json.loads(c["data"]) for c in covers]
            result.append(
                {
                    **dict(row),
                    "books": [
                        {k: b[k] for k in ("title", "author", "cover_url", "key")} for b in books
                    ],
                }
            )
    return result


@router.post("", status_code=201)
async def start_conversation(intake: Intake, reader: Reader = Depends(settled_reader)):
    with db.write() as conn:
        event = limits.claim(conn, reader.id, "message")

    crisis = safety.mentions_crisis(intake.note)
    try:
        reply = await _ask_guide(intake.model_dump(), [], "none", reader.id)
        if crisis:
            reply = _ensure_care(reply)
    except ai.AIUnavailable as error:
        limits.refund(event)
        if not crisis:
            raise HTTPException(503, str(error)) from None
        reply = _caring_reply("A hard day")

    conversation_id = db.new_id()
    with db.write() as conn:
        conn.execute(
            "INSERT INTO conversations (id, user_id, title, intake, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (conversation_id, reader.id, "", intake.model_dump_json(), db.now(), db.now()),
        )
        _save_reply(conn, conversation_id, reply)
        return conversation_view(conn, own_conversation(conn, conversation_id, reader.id))


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str, reader: Reader = Depends(settled_reader)):
    with db.read() as conn:
        return conversation_view(conn, own_conversation(conn, conversation_id, reader.id))


@router.post("/{conversation_id}/messages")
async def send_message(
    conversation_id: str, body: NewMessage, reader: Reader = Depends(settled_reader)
):
    content = body.content.strip()
    if not content:
        raise HTTPException(400, "Please write something first.")

    with db.read() as conn:
        own_conversation(conn, conversation_id, reader.id)
    lock = _locks[conversation_id]
    if lock.locked():
        raise HTTPException(409, "The guide is still answering your last message.")
    async with lock:
        with db.write() as conn:
            row = own_conversation(conn, conversation_id, reader.id)
            history = [
                {"role": m["role"], "content": m["content"]}
                for m in conn.execute(
                    "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id",
                    (conversation_id,),
                )
            ]
            if sum(m["role"] == "user" for m in history) >= MAX_READER_MESSAGES:
                raise HTTPException(
                    409, "This conversation is full. You can look for books, or start a new one."
                )
            event = limits.claim(conn, reader.id, "message")

        crisis = safety.mentions_crisis(content)
        history.append({"role": "user", "content": content})
        try:
            reply = await _ask_guide(
                json.loads(row["intake"]), history, row["support_state"], reader.id
            )
            if crisis:
                reply = _ensure_care(reply)
        except ai.AIUnavailable as error:
            limits.refund(event)
            if not crisis:
                # Nothing was saved; the app keeps the text so it can be sent again.
                raise HTTPException(503, str(error)) from None
            reply = _caring_reply(row["title"])

        with db.write() as conn:
            own_conversation(conn, conversation_id, reader.id)  # may be deleted meanwhile
            conn.execute(
                "INSERT INTO messages (conversation_id, role, content, created_at)"
                " VALUES (?, 'user', ?, ?)",
                (conversation_id, content, db.now()),
            )
            _save_reply(conn, conversation_id, reply)
            return conversation_view(conn, own_conversation(conn, conversation_id, reader.id))


@router.post("/{conversation_id}/support/acknowledge")
def acknowledge_support(conversation_id: str, reader: Reader = Depends(settled_reader)):
    with db.write() as conn:
        own_conversation(conn, conversation_id, reader.id)
        conn.execute(
            "UPDATE conversations SET support_state='acknowledged' WHERE id=?"
            " AND support_state='active'",
            (conversation_id,),
        )
        return conversation_view(conn, own_conversation(conn, conversation_id, reader.id))


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, reader: Reader = Depends(settled_reader)):
    with db.write() as conn:
        own_conversation(conn, conversation_id, reader.id)
        conn.execute("DELETE FROM conversations WHERE id=?", (conversation_id,))
    _locks.pop(conversation_id, None)
