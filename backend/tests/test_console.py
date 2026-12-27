from app import db
from app.config import get_config

from .conftest import INTAKE, sign_up, wait_for


def test_console_is_closed_to_everyone_else(reader):
    for path in ("settings", "prompts", "usage", "readers", "comparisons"):
        assert reader.get(f"/api/experimenter/{path}").status_code == 401
    wrong = {"username": "lab", "password": "nope"}
    assert reader.post("/api/experimenter/login", json=wrong).status_code == 401


def test_changing_the_console_password_ends_its_sessions(console, monkeypatch):
    assert console.get("/api/experimenter/settings").status_code == 200
    monkeypatch.setattr(get_config(), "experimenter_password", "a new one")
    assert console.get("/api/experimenter/settings").status_code == 401


def test_signup_key_set_in_the_console_replaces_the_environment_one(console):
    path = "/api/experimenter/keys/signup"
    status = console.put(path, json={"value": "autumn-readers"}).json()
    assert status["source"] == "console"
    assert sign_up(console).status_code == 403
    assert sign_up(console, secret_key="autumn-readers").status_code == 201
    with db.read() as conn:
        stored = conn.execute("SELECT ciphertext FROM secrets").fetchone()[0]
    assert "autumn" not in stored
    assert console.delete(path).json()["source"] == "environment"
    assert sign_up(console, email="b@example.com").status_code == 201


def test_unreadable_signup_override_does_not_reopen_the_old_key(console, monkeypatch):
    console.put("/api/experimenter/keys/signup", json={"value": "autumn-readers"})
    monkeypatch.setattr(get_config(), "app_secret", "changed")
    assert sign_up(console).status_code == 503


def test_keys_are_never_returned_and_need_app_secret(console, monkeypatch):
    console.put("/api/experimenter/keys/openai", json={"value": "sk-very-secret-value-9876"})
    text = console.get("/api/experimenter/settings").text
    assert "very-secret" not in text and "9876" in text
    monkeypatch.setattr(get_config(), "app_secret", "")
    answer = console.put("/api/experimenter/keys/openai", json={"value": "sk-another"})
    assert answer.status_code == 409


def test_model_order_and_fallback_switch(console, ai):
    sign_up(console)
    settings = console.get("/api/experimenter/settings").json()["ai"]
    settings["chat"].reverse()
    settings["fallback_enabled"] = True
    assert console.put("/api/experimenter/settings/ai", json=settings).status_code == 200
    console.post("/api/conversations", json=INTAKE)
    assert ai.calls[-1][0] == "openai"  # the first two have no key

    settings["chat"] = [{"provider": "openai", "model": "my-model", "enabled": True}] + settings[
        "chat"
    ]
    settings["fallback_enabled"] = False
    console.put("/api/experimenter/settings/ai", json=settings)
    ai.calls.clear()
    ai.fail = {"openai"}
    assert console.post("/api/conversations", json=INTAKE).status_code == 503
    assert [(c[0], c[1]) for c in ai.calls] == [("openai", "my-model")]

    for choice in settings["chat"]:
        choice["enabled"] = False
    assert console.put("/api/experimenter/settings/ai", json=settings).status_code == 400


def test_prompt_versions(console, ai):
    path = "/api/experimenter/prompts/conversation"
    for text in ("First custom prompt for the guide.", "Second custom prompt for the guide."):
        assert console.post(path, json={"body": text}).status_code == 201
    sign_up(console)
    console.post("/api/conversations", json=INTAKE)
    assert ai.calls[-1][2].system.startswith("Second custom")
    assert "Fixed rules" in ai.calls[-1][2].system  # safety cannot be edited away

    prompt = console.get("/api/experimenter/prompts").json()[0]
    oldest = prompt["versions"][-1]
    console.post(f"{path}/versions/{oldest['id']}/activate", json={})
    assert console.get("/api/experimenter/prompts").json()[0]["body"].startswith("First")
    console.post(f"{path}/reset", json={})
    prompt = console.get("/api/experimenter/prompts").json()[0]
    assert prompt["body"] == prompt["default"] and len(prompt["versions"]) == 2


def test_usage_and_spending_cap(console, ai):
    sign_up(console)
    assert console.post("/api/conversations", json=INTAKE).status_code == 201
    usage = console.get("/api/experimenter/usage").json()
    assert usage["totals"]["calls"] == 1
    assert round(usage["totals"]["cost_usd"], 6) == 0.006  # 1000 in, 100 out on Opus 5.6
    assert usage["recent"][0]["reader"] == "Reader"

    limits = console.get("/api/experimenter/settings").json()["limits"] | {"spend_total_usd": 0.001}
    assert console.put("/api/experimenter/settings/limits", json=limits).status_code == 200
    assert console.post("/api/conversations", json=INTAKE).status_code == 429


def test_readers_conversations_pause_and_password_reset(console, ai):
    sign_up(console)
    console.post("/api/conversations", json=INTAKE)
    person = console.get("/api/experimenter/readers").json()[0]
    talks = console.get(f"/api/experimenter/readers/{person['id']}/conversations").json()
    assert talks[0]["messages"][0]["content"] == "What do you miss most?"

    path = f"/api/experimenter/readers/{person['id']}"
    temporary = console.post(f"{path}/reset-password", json={}).json()["temporary_password"]
    assert console.get("/api/auth/me").status_code == 401
    login = {"email": "reader@example.com", "password": temporary}
    assert console.post("/api/auth/login", json=login).status_code == 200
    assert console.get("/api/conversations").status_code == 403  # must choose a new one first
    change = {"current_password": temporary, "new_password": "brand new words"}
    assert console.post("/api/auth/password", json=change).status_code == 200
    assert console.get("/api/conversations").status_code == 200

    console.patch(path, json={"disabled": True})
    assert console.get("/api/auth/me").status_code == 401
    login["password"] = "brand new words"
    assert console.post("/api/auth/login", json=login).status_code == 403


def test_side_by_side_comparison(console, ai, catalogue):
    ai.fail = {"openai"}
    body = {
        "profile": "A nurse in her thirties who has just moved cities after a divorce.",
        "models": [
            {"provider": "anthropic", "model": "claude-opus-5-6"},
            {"provider": "openai", "model": "gpt-6.2-sol"},
        ],
    }
    started = console.post("/api/experimenter/comparisons", json=body)
    assert started.status_code == 202
    result = wait_for(console, f"/api/experimenter/comparisons/{started.json()['id']}")
    good, bad = result["results"]
    assert good["status"] == "done" and len(good["books"]) == 5 and good["cost_usd"] > 0
    assert bad["status"] == "failed" and "secret" not in bad["error"]
