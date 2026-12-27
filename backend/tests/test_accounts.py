from app.config import get_config

from .conftest import sign_up


def test_signup_needs_the_secret_key_and_consent(client):
    assert sign_up(client, secret_key="wrong").status_code == 403
    assert sign_up(client, consent=False).status_code == 400
    assert client.get("/api/auth/me").status_code == 401
    assert sign_up(client).status_code == 201
    assert client.get("/api/auth/me").json()["email"] == "reader@example.com"


def test_signup_is_closed_without_any_key(client, monkeypatch):
    monkeypatch.setattr(get_config(), "signup_secret_key", "")
    assert sign_up(client).status_code == 503


def test_same_email_in_other_case_is_refused(reader):
    assert sign_up(reader, email="READER@example.com").status_code == 409


def test_login_logout(reader):
    reader.post("/api/auth/logout", json={})
    assert reader.get("/api/auth/me").status_code == 401
    wrong = {"email": "reader@example.com", "password": "nope"}
    assert reader.post("/api/auth/login", json=wrong).status_code == 401
    right = {"email": "Reader@example.com", "password": "correct horse"}
    assert reader.post("/api/auth/login", json=right).status_code == 200
    assert reader.get("/api/auth/me").status_code == 200


def test_repeated_wrong_passwords_are_slowed_down(reader):
    wrong = {"email": "reader@example.com", "password": "nope"}
    codes = [reader.post("/api/auth/login", json=wrong).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def test_repeated_wrong_secret_keys_are_slowed_down(client):
    codes = [sign_up(client, secret_key="guess").status_code for _ in range(11)]
    assert codes[10] == 429


def test_validation_message_is_a_sentence_without_the_password(client):
    response = sign_up(client, password="short")
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert "short" not in response.json()["detail"].split(":")[0]


def test_changing_password_signs_out_other_devices(reader):
    old_cookie = reader.cookies["resonate_session"]
    body = {"current_password": "correct horse", "new_password": "battery staple"}
    assert reader.post("/api/auth/password", json=body).status_code == 200
    assert reader.get("/api/auth/me").status_code == 200
    reader.cookies.clear()
    reader.cookies.set("resonate_session", old_cookie)
    assert reader.get("/api/auth/me").status_code == 401


def test_delete_account_removes_everything(reader, ai):
    from app import db

    from .conftest import INTAKE

    assert reader.post("/api/conversations", json=INTAKE).status_code == 201
    assert reader.post("/api/auth/delete-account", json={"password": "x"}).status_code == 403
    ok = reader.post("/api/auth/delete-account", json={"password": "correct horse"})
    assert ok.status_code == 204
    with db.read() as conn:
        for table in ("users", "conversations", "messages", "sessions"):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_responses_are_never_cacheable_and_forms_are_refused(reader):
    response = reader.get("/api/auth/me")
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["cdn-cache-control"] == "no-store"
    assert reader.post("/api/auth/logout", data={"a": "b"}).status_code == 415
