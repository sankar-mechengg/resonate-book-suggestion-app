import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .. import db
from ..security import Reader, settled_reader

router = APIRouter(prefix="/api/reading-list", tags=["reading list"])


class Save(BaseModel):
    book_id: str


class Update(BaseModel):
    status: Literal["want", "reading", "finished"]


@router.get("")
def list_books(reader: Reader = Depends(settled_reader)):
    with db.read() as conn:
        rows = conn.execute(
            "SELECT id, data, status, created_at FROM reading_list WHERE user_id=?"
            " ORDER BY created_at DESC",
            (reader.id,),
        ).fetchall()
    return [
        {
            "id": r["id"],
            "status": r["status"],
            "created_at": r["created_at"],
            "book": json.loads(r["data"]),
        }
        for r in rows
    ]


@router.post("", status_code=201)
def save_book(body: Save, reader: Reader = Depends(settled_reader)):
    with db.write() as conn:
        book = conn.execute(
            "SELECT b.data FROM recommended_books b JOIN recommendation_sets s ON s.id=b.set_id"
            " WHERE b.id=? AND s.user_id=?",
            (body.book_id, reader.id),
        ).fetchone()
        if not book:
            raise HTTPException(404, "That book could not be found.")
        conn.execute(
            "INSERT INTO reading_list (id, user_id, book_key, data, created_at)"
            " VALUES (?, ?, ?, ?, ?) ON CONFLICT(user_id, book_key) DO NOTHING",
            (db.new_id(), reader.id, json.loads(book["data"])["key"], book["data"], db.now()),
        )
    return {"ok": True}


@router.patch("/{item_id}")
def update_book(item_id: str, body: Update, reader: Reader = Depends(settled_reader)):
    with db.write() as conn:
        changed = conn.execute(
            "UPDATE reading_list SET status=? WHERE id=? AND user_id=?",
            (body.status, item_id, reader.id),
        ).rowcount
    if not changed:
        raise HTTPException(404, "That book is no longer on your list.")
    return {"ok": True}


@router.delete("/by-key/{book_key}", status_code=204)
def remove_by_key(book_key: str, reader: Reader = Depends(settled_reader)):
    with db.write() as conn:
        conn.execute(
            "DELETE FROM reading_list WHERE book_key=? AND user_id=?", (book_key, reader.id)
        )
