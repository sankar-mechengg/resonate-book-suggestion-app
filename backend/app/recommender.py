"""Turns a conversation into books: research, match, then check they are real."""

import json
import re
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from pydantic import BaseModel, Field, field_validator

from . import db
from .ai import router
from .ai.base import Request, Result, Source
from .ai.prompts import MATCH_SCHEMA, SAFETY_BOOKS
from .books import Lookup, best_year, book_key, look_up_all
from .settings_store import ai_settings, get_prompt

T = TypeVar("T")
# Runs a request on some model: (request, parse, task) -> (value, result)
Runner = Callable[[Request, Callable[[str], T], str], Awaitable[tuple[T, Result]]]
OnStage = Callable[[str], None]


class NotEnoughBooks(Exception):
    pass


# --- what the matching step must return ---------------------------------------
class Parallel(BaseModel):
    theme: str
    yours: str
    theirs: str


class Scores(BaseModel):
    events: int
    feelings: int
    character: int

    @field_validator("*")
    @classmethod
    def clamp(cls, value: int) -> int:
        return max(0, min(100, value))

    @property
    def overall(self) -> int:
        return round(self.events * 0.35 + self.feelings * 0.4 + self.character * 0.25)


class MatchedBook(BaseModel):
    title: str = Field(min_length=1)
    author: str = Field(min_length=1)
    year: int
    kind: str
    main_character: str
    about: str = Field(min_length=1)
    relevance: str = Field(min_length=1)
    why_now: str
    parallels: list[Parallel]
    scores: Scores
    heaviness: int
    content_note: str
    source_ids: list[int]

    @field_validator("heaviness")
    @classmethod
    def clamp(cls, value: int) -> int:
        return max(1, min(5, value))


class Matching(BaseModel):
    portrait: str
    books: list[MatchedBook] = Field(min_length=1)


def _parse_matching(text: str) -> Matching:
    return Matching.model_validate(router.parse_json(text))


def _parse_notes(text: str) -> str:
    if len(text.strip()) < 80:
        raise ValueError("The research notes were empty.")
    return text.strip()


# --- describing the reader ------------------------------------------------------
def describe_intake(intake: dict[str, Any]) -> str:
    lines = [
        f"Stage of life: {intake['life_stage']}",
        f"What is happening: {', '.join(intake['happening'])}",
        f"Feeling: {', '.join(intake['feelings'])}",
        f"Hoping a book will offer: {', '.join(intake['hopes'])}",
        f"Kind of book preferred: {intake['book_kind']}",
    ]
    if intake.get("note"):
        lines.append(f"In their own words: {intake['note']}")
    return "\n".join(lines)


def describe_reader(conversation_id: str) -> str:
    with db.read() as conn:
        conversation = conn.execute(
            "SELECT intake, support_state FROM conversations WHERE id=?", (conversation_id,)
        ).fetchone()
        messages = conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id",
            (conversation_id,),
        ).fetchall()
    speaker = {"user": "Reader", "assistant": "Guide"}
    parts = [
        "WHAT THE READER CHOSE",
        describe_intake(json.loads(conversation["intake"])),
        "",
        "THE CONVERSATION",
        *(f"{speaker[m['role']]}: {m['content']}" for m in messages),
    ]
    if conversation["support_state"] != "none":
        parts += [
            "",
            "CARE: This reader has recently been in serious distress. Choose gentle, hopeful books.",
        ]
    return "\n".join(parts)


# --- finding books ----------------------------------------------------------------
def _exclusions(books: list[tuple[str, str]]) -> str:
    if not books:
        return ""
    listed = "\n".join(f"- {title} by {author}" for title, author in books)
    return f"\n\nDO NOT SUGGEST THESE (already suggested or read):\n{listed}"


def _match_sources(ids: list[int], sources: list[Source]) -> list[dict]:
    """Only links the search really returned can reach the reader."""
    return [
        {
            "title": sources[i - 1].title or re.sub(r"^https?://(www\.)?|/.*$", "", sources[i - 1].url),
            "url": sources[i - 1].url,
        }
        for i in dict.fromkeys(ids)
        if 1 <= i <= len(sources)
    ][:4]


def _present(book: MatchedBook, lookup: Lookup, sources: list[Source]) -> dict:
    entry = lookup.entry
    return {
        "key": book_key(book.title, book.author),
        "title": book.title,
        "author": book.author,
        "year": best_year(book.year, entry.year if entry else None),
        "kind": book.kind,
        "main_character": book.main_character,
        "about": book.about,
        "relevance": book.relevance,
        "why_now": book.why_now,
        "parallels": [p.model_dump() for p in book.parallels[:4]],
        "scores": book.scores.model_dump(),
        "match": book.scores.overall,
        "heaviness": book.heaviness,
        "content_note": book.content_note.strip(),
        "sources": _match_sources(book.source_ids, sources),
        "cover_url": entry.cover_url if entry else None,
        "catalogue_url": entry.catalogue_url if entry else None,
        "verified": lookup.status == "found",
    }


async def _search_round(
    reader: str,
    runner: Runner,
    needed: int,
    request_note: str,
    exclude: list[tuple[str, str]],
    on_stage: OnStage,
) -> tuple[str, list[tuple[str, dict]]]:
    """One pass of research, matching and checking: (portrait, [(status, book)])."""
    searches = ai_settings().max_web_searches
    note = f"\n\nREQUEST\n{request_note}" if request_note else ""
    context = f"{reader}{note}{_exclusions(exclude)}"

    on_stage("searching")
    notes, research = await runner(
        Request(
            system=get_prompt("research") + SAFETY_BOOKS,
            messages=[
                {
                    "role": "user",
                    "content": f"{context}\n\nFind {needed * 2 + 2} candidate books."
                    f" Use at most {searches} web searches.",
                }
            ],
            max_web_searches=searches,
            max_tokens=24000,
            effort="medium",
        ),
        _parse_notes,
        "research",
    )

    on_stage("matching")
    source_list = "\n".join(
        f"[{i}] {s.title or 'Untitled'} | {s.url}" for i, s in enumerate(research.sources, 1)
    )
    matching, _ = await runner(
        Request(
            system=get_prompt("matching") + SAFETY_BOOKS,
            messages=[
                {
                    "role": "user",
                    "content": f"{context}\n\nRESEARCH NOTES\n{notes}"
                    f"\n\nSOURCE LIST\n{source_list or '(none)'}"
                    f"\n\nChoose the best {needed + 3} books, strongest first.",
                }
            ],
            schema=MATCH_SCHEMA,
            max_tokens=24000,
            effort="medium",
        ),
        _parse_matching,
        "matching",
    )
    on_stage("checking")
    taken = {book_key(title, author) for title, author in exclude}
    fresh = [b for b in matching.books if book_key(b.title, b.author) not in taken]
    lookups = await look_up_all([(b.title, b.author) for b in fresh])
    return matching.portrait, [
        (lookup.status, _present(book, lookup, research.sources))
        for book, lookup in zip(fresh, lookups, strict=True)
    ]


async def find_books(
    reader: str,
    runner: Runner,
    *,
    count: int = 5,
    request_note: str = "",
    exclude: list[tuple[str, str]] | None = None,
    on_stage: OnStage = lambda stage: None,
) -> tuple[str, list[dict]]:
    """Returns (portrait, books), strongest match first."""
    exclude = list(exclude or [])
    portrait = ""
    chosen: dict[str, dict] = {}
    unproved: dict[str, dict] = {}

    # A second round only happens when too few of the first books check out.
    for _ in range(2):
        try:
            words, books = await _search_round(
                reader, runner, count - len(chosen), request_note, exclude, on_stage
            )
        except Exception:
            if not chosen and not unproved:
                raise
            break  # keep what the first round found
        portrait = portrait or words
        for status, book in books:
            if status == "found":
                chosen.setdefault(book["key"], book)
            elif status == "unknown":
                unproved.setdefault(book["key"], book)
        # Books no catalogue could be asked about only fill remaining gaps,
        # and are labelled as unchecked in the app.
        if len(chosen) + len(unproved) >= count:
            break
        exclude += [(book["title"], book["author"]) for _, book in books]

    ranked = sorted(chosen.values(), key=lambda b: -b["match"])[:count]
    ranked += sorted(unproved.values(), key=lambda b: -b["match"])[: count - len(ranked)]
    if not ranked:
        raise NotEnoughBooks
    return portrait, sorted(ranked, key=lambda b: -b["match"])


def router_runner(user_id: str, prefix: str = "") -> Runner:
    async def run(request: Request, parse: Callable[[str], T], task: str) -> tuple[T, Result]:
        return await router.run("search", request, parse, task=prefix + task, user_id=user_id)

    return run
