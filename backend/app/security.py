"""Passwords, sessions, encryption of console secrets, and attempt throttling."""

import base64
import hashlib
import hmac
import secrets as pysecrets
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Cookie, Depends, HTTPException, Request, Response

from . import db
from .config import get_config

READER_COOKIE = "resonate_session"
EXPERIMENTER_COOKIE = "resonate_console"
READER_TTL = 30 * 24 * 3600
EXPERIMENTER_TTL = 12 * 3600

_hasher = PasswordHasher()
# Verified against when an email is unknown, so timing does not reveal accounts.
_DUMMY_HASH = _hasher.hash("no-such-account")


# --- passwords ---------------------------------------------------------------
def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored: str | None, password: str) -> bool:
    try:
        ok = _hasher.verify(stored or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return ok and stored is not None


def same_text(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


# --- encryption of secrets saved from the console -----------------------------
def _fernet() -> Fernet:
    secret = get_config().app_secret
    if not secret:
        raise HTTPException(
            409, "Set APP_SECRET in the backend environment before saving keys here."
        )
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str | None:
    """None when APP_SECRET is missing or has changed since the value was saved."""
    if not get_config().app_secret:
        return None
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        return None


# --- throttling --------------------------------------------------------------
def check_attempts(bucket: str, limit: int, window: int) -> None:
    with db.read() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM auth_attempts WHERE bucket=? AND created_at>?",
            (bucket, db.now() - window),
        ).fetchone()[0]
    if count >= limit:
        raise HTTPException(429, "Too many attempts. Please wait a few minutes and try again.")


def record_attempt(*buckets: str) -> None:
    with db.write() as conn:
        conn.execute("DELETE FROM auth_attempts WHERE created_at<?", (db.now() - 86400,))
        conn.executemany(
            "INSERT INTO auth_attempts (bucket, created_at) VALUES (?, ?)",
            [(b, db.now()) for b in buckets],
        )


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host if request.client else "unknown"


# --- sessions ----------------------------------------------------------------
def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _console_fingerprint() -> str:
    config = get_config()
    text = f"{config.experimenter_username}\0{config.experimenter_password}"
    return hashlib.sha256(text.encode()).hexdigest()


def _set_cookie(response: Response, name: str, token: str, max_age: int) -> None:
    response.set_cookie(
        name,
        token,
        max_age=max_age,
        httponly=True,
        secure=get_config().is_production,
        samesite="lax",
        path="/",
    )


def open_session(response: Response, kind: str, user_id: str | None = None) -> None:
    token = pysecrets.token_urlsafe(32)
    ttl = READER_TTL if kind == "reader" else EXPERIMENTER_TTL
    fingerprint = _console_fingerprint() if kind == "experimenter" else None
    with db.write() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at<?", (db.now(),))
        conn.execute(
            "INSERT INTO sessions (token_hash, kind, user_id, fingerprint, created_at, expires_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (_token_hash(token), kind, user_id, fingerprint, db.now(), db.now() + ttl),
        )
    _set_cookie(response, READER_COOKIE if kind == "reader" else EXPERIMENTER_COOKIE, token, ttl)


def close_session(response: Response, name: str, token: str | None) -> None:
    if token:
        with db.write() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(token),))
    response.delete_cookie(name, path="/")


@dataclass
class Reader:
    id: str
    name: str
    email: str
    must_change_password: bool


def current_reader(resonate_session: str | None = Cookie(default=None)) -> Reader:
    if resonate_session:
        with db.read() as conn:
            row = conn.execute(
                "SELECT u.id, u.name, u.email, u.must_change_password FROM sessions s"
                " JOIN users u ON u.id = s.user_id"
                " WHERE s.token_hash=? AND s.kind='reader' AND s.expires_at>? AND u.disabled=0",
                (_token_hash(resonate_session), db.now()),
            ).fetchone()
        if row:
            return Reader(row["id"], row["name"], row["email"], bool(row["must_change_password"]))
    raise HTTPException(401, "Please log in to continue.")


def settled_reader(reader: Reader = Depends(current_reader)) -> Reader:
    """A reader who does not still have to replace a temporary password."""
    if reader.must_change_password:
        raise HTTPException(403, "Please choose a new password first.")
    return reader


def current_experimenter(resonate_console: str | None = Cookie(default=None)) -> None:
    config = get_config()
    if resonate_console and config.experimenter_username and config.experimenter_password:
        with db.read() as conn:
            row = conn.execute(
                "SELECT fingerprint FROM sessions"
                " WHERE token_hash=? AND kind='experimenter' AND expires_at>?",
                (_token_hash(resonate_console), db.now()),
            ).fetchone()
        if row and same_text(row["fingerprint"], _console_fingerprint()):
            return
    raise HTTPException(401, "Please log in to the experimenter console.")
