"""Checks that a book is real, using Open Library and Google Books."""

import asyncio
import json
import logging
import re
import unicodedata
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from typing import Literal

import httpx

from . import db
from .config import get_config

log = logging.getLogger("resonate.books")
_CACHE_SECONDS = 30 * 86400
_HEADERS = {"User-Agent": "Resonate/1.0 (book catalogue check)"}


@dataclass
class CatalogueEntry:
    year: int | None
    cover_url: str | None
    catalogue_url: str | None


@dataclass
class Lookup:
    # unknown = a catalogue could not be reached, so nothing was proved
    status: Literal["found", "missing", "unknown"]
    entry: CatalogueEntry | None = None


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower().replace("&", "and")
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def main_title(title: str) -> str:
    return re.split(r"\s*[:(]\s*|\s+[–—]\s+", title.strip(), maxsplit=1)[0] or title


def _title_key(title: str) -> str:
    return re.sub(r"^(the|a|an) ", "", _plain(main_title(title)))


def _surname(author: str) -> str:
    first_author = re.split(r",| and | & |;", author)[0]
    words = [w for w in _plain(first_author).split() if w not in {"jr", "sr", "ii", "iii", "phd"}]
    return words[-1] if words else ""


def book_key(title: str, author: str) -> str:
    return f"{_title_key(title)}|{_surname(author)}"


def _matches(title: str, author: str, found_title: str, found_authors: list[str]) -> bool:
    wanted, found = _title_key(title), _title_key(found_title)
    if not wanted or not found:
        return False
    if wanted != found and SequenceMatcher(None, wanted, found).ratio() < 0.88:
        return False
    surname = _surname(author)
    return bool(surname) and any(surname in _plain(name).split() for name in found_authors)


async def _open_library(
    client: httpx.AsyncClient, title: str, author: str
) -> CatalogueEntry | None:
    response = await client.get(
        "https://openlibrary.org/search.json",
        params={
            "title": main_title(title),
            "author": _surname(author),
            "limit": 10,
            # A translated book may be filed under its original title and the
            # author's name in another script, so ask for both variants too.
            "fields": "key,title,author_name,author_alternative_name,first_publish_year,cover_i,"
            "editions,editions.title,editions.cover_i",
        },
    )
    response.raise_for_status()
    hits = []
    for doc in response.json().get("docs", []):
        editions = (doc.get("editions") or {}).get("docs") or [{}]
        titles = (doc.get("title", ""), editions[0].get("title", ""))
        names = (doc.get("author_name") or []) + (doc.get("author_alternative_name") or [])
        if any(_matches(title, author, t, names) for t in titles):
            # The edition's cover is the one in the language that matched.
            hits.append((doc, editions[0].get("cover_i") or doc.get("cover_i")))
    if not hits:
        return None
    # The first hit is the best known; prefer one that has a cover.
    doc, cover = next((hit for hit in hits if hit[1]), hits[0])
    return CatalogueEntry(
        year=doc.get("first_publish_year"),
        cover_url=f"https://covers.openlibrary.org/b/id/{cover}-L.jpg" if cover else None,
        catalogue_url=f"https://openlibrary.org{doc['key']}",
    )


async def _google_books(
    client: httpx.AsyncClient, title: str, author: str
) -> CatalogueEntry | None:
    params = {
        "q": f'intitle:"{main_title(title)}" inauthor:"{_surname(author)}"',
        "maxResults": 5,
        "printType": "books",
    }
    if key := get_config().google_books_api_key:
        params["key"] = key
    response = await client.get("https://www.googleapis.com/books/v1/volumes", params=params)
    response.raise_for_status()
    for item in response.json().get("items", []):
        info = item.get("volumeInfo", {})
        if not _matches(title, author, info.get("title", ""), info.get("authors") or []):
            continue
        cover = (info.get("imageLinks") or {}).get("thumbnail")
        year = re.match(r"\d{4}", info.get("publishedDate", ""))
        return CatalogueEntry(
            year=int(year.group()) if year else None,
            cover_url=cover.replace("http://", "https://").replace("&edge=curl", "")
            if cover
            else None,
            catalogue_url=f"https://books.google.com/books?id={item['id']}",
        )
    return None


def best_year(claimed: int, catalogue: int | None) -> int | None:
    """Catalogues date some books by a reprint or by plain mistake, so their
    year only corrects a claim it is close to."""
    if catalogue and (not claimed or abs(claimed - catalogue) <= 10):
        return min(claimed, catalogue) if claimed else catalogue
    return claimed or None


def _from_cache(key: str) -> Lookup | None:
    with db.read() as conn:
        row = conn.execute(
            "SELECT data FROM book_cache WHERE key=? AND created_at>?",
            (key, db.now() - _CACHE_SECONDS),
        ).fetchone()
    return Lookup("found", CatalogueEntry(**json.loads(row["data"]))) if row else None


def _to_cache(key: str, entry: CatalogueEntry) -> None:
    with db.write() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO book_cache (key, data, created_at) VALUES (?, ?, ?)",
            (key, db.dumps(asdict(entry)), db.now()),
        )


async def _lookup(client: httpx.AsyncClient, title: str, author: str) -> Lookup:
    key = book_key(title, author)
    if cached := _from_cache(key):
        return cached

    entry: CatalogueEntry | None = None
    failed: set[str] = set()
    for search in (_open_library, _google_books):
        try:
            found = await search(client, title, author)
        except (httpx.HTTPError, ValueError, KeyError) as error:
            log.warning("%s failed: %s", search.__name__, type(error).__name__)
            failed.add(search.__name__)
            continue
        if entry is None:
            entry = found
        elif found and not entry.cover_url:
            entry.cover_url = found.cover_url
        if entry and entry.cover_url:
            break

    if entry:
        if entry.cover_url or not failed:
            _to_cache(key, entry)
        return Lookup("found", entry)
    # Open Library is the main judge. Google Books often refuses requests made
    # without a key, and that must not let an invented title through.
    return Lookup("unknown" if "_open_library" in failed else "missing")


async def look_up_all(wanted: list[tuple[str, str]]) -> list[Lookup]:
    """Look up (title, author) pairs, in order."""
    gate = asyncio.Semaphore(4)
    async with httpx.AsyncClient(headers=_HEADERS, timeout=15, follow_redirects=True) as client:

        async def one(title: str, author: str) -> Lookup:
            async with gate:
                return await _lookup(client, title, author)

        return await asyncio.gather(*(one(title, author) for title, author in wanted))
