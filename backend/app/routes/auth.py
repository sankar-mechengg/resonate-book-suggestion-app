from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field, field_validator

from .. import db
from ..limits import remaining
from ..security import (
    READER_COOKIE,
    Reader,
    check_attempts,
    client_ip,
    close_session,
    current_reader,
    hash_password,
    open_session,
    record_attempt,
    same_text,
    verify_password,
)
from ..settings_store import get_secret

router = APIRouter(prefix="/api/auth", tags=["accounts"])

Password = Field(min_length=8, max_length=200)


class SignUp(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    email: EmailStr
    password: str = Password
    secret_key: str = Field(min_length=1, max_length=200)
    consent: bool

    @field_validator("name")
    @classmethod
    def tidy(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Please enter your name.")
        return value.strip()


class LogIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class ChangePassword(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Password


class DeleteAccount(BaseModel):
    password: str = Field(max_length=200)


@router.post("/signup", status_code=201)
def sign_up(body: SignUp, request: Request, response: Response):
    bucket = f"signup:{client_ip(request)}"
    check_attempts(bucket, 10, 900)
    check_attempts("signup:all", 100, 900)

    expected = get_secret("signup")
    if not expected:
        raise HTTPException(503, "Sign-up is closed: no secret key has been set yet.")
    if not same_text(body.secret_key.strip(), expected):
        record_attempt(bucket, "signup:all")
        raise HTTPException(403, "That secret key is not right. Check it with whoever invited you.")
    if not body.consent:
        raise HTTPException(400, "Please confirm the privacy notice to create an account.")

    user_id = db.new_id()
    password_hash = hash_password(body.password)
    with db.write() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email=?", (body.email,)).fetchone():
            raise HTTPException(409, "There is already an account with this email. Try logging in.")
        conn.execute(
            "INSERT INTO users (id, name, email, password_hash, consent_at, created_at,"
            " last_seen_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, body.name, body.email, password_hash, db.now(), db.now(), db.now()),
        )
    open_session(response, "reader", user_id)
    return {"name": body.name}


@router.post("/login")
def log_in(body: LogIn, request: Request, response: Response):
    by_ip = f"login:{client_ip(request)}"
    by_account = f"login:{body.email.lower()}"
    check_attempts(by_ip, 30, 900)
    check_attempts(by_account, 10, 900)

    with db.read() as conn:
        user = conn.execute(
            "SELECT id, name, password_hash, disabled FROM users WHERE email=?", (body.email,)
        ).fetchone()
    if not verify_password(user["password_hash"] if user else None, body.password):
        record_attempt(by_ip, by_account)
        raise HTTPException(401, "That email and password do not match.")
    if user["disabled"]:
        raise HTTPException(403, "This account has been paused. Please contact whoever invited you.")
    with db.write() as conn:
        conn.execute("UPDATE users SET last_seen_at=? WHERE id=?", (db.now(), user["id"]))
    open_session(response, "reader", user["id"])
    return {"name": user["name"]}


@router.post("/logout", status_code=204)
def log_out(response: Response, resonate_session: str | None = Cookie(default=None)):
    close_session(response, READER_COOKIE, resonate_session)


@router.get("/me")
def me(reader: Reader = Depends(current_reader)):
    return {
        "name": reader.name,
        "email": reader.email,
        "must_change_password": reader.must_change_password,
        "remaining": remaining(reader.id),
    }


def _confirm_password(reader: Reader, password: str) -> None:
    bucket = f"login:{reader.email.lower()}"
    check_attempts(bucket, 10, 900)
    with db.read() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id=?", (reader.id,)).fetchone()
    if not verify_password(row["password_hash"] if row else None, password):
        record_attempt(bucket)
        raise HTTPException(403, "Your current password is not right.")


@router.post("/password")
def change_password(
    body: ChangePassword, response: Response, reader: Reader = Depends(current_reader)
):
    _confirm_password(reader, body.current_password)
    if body.new_password == body.current_password:
        raise HTTPException(400, "Please choose a password that is different from the current one.")
    password_hash = hash_password(body.new_password)
    with db.write() as conn:
        conn.execute(
            "UPDATE users SET password_hash=?, must_change_password=0 WHERE id=?",
            (password_hash, reader.id),
        )
        # Signs out every other device.
        conn.execute("DELETE FROM sessions WHERE user_id=?", (reader.id,))
    open_session(response, "reader", reader.id)
    return {"ok": True}


@router.post("/delete-account", status_code=204)
def delete_account(
    body: DeleteAccount, response: Response, reader: Reader = Depends(current_reader)
):
    _confirm_password(reader, body.password)
    with db.write() as conn:
        conn.execute("DELETE FROM users WHERE id=?", (reader.id,))
    response.delete_cookie(READER_COOKIE, path="/")
