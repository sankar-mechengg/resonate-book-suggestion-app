import json
import os
import tempfile

# Set before the app reads its configuration, and stronger than backend/.env,
# so tests never touch real keys or real data.
os.environ.update(
    DATA_DIR=tempfile.mkdtemp(prefix="resonate-test-"),
    SIGNUP_SECRET_KEY="join-the-club",
    EXPERIMENTER_USERNAME="lab",
    EXPERIMENTER_PASSWORD="lab-password",
    APP_SECRET="test-secret",
    ANTHROPIC_API_KEY="",
    OPENAI_API_KEY="",
    GEMINI_API_KEY="",
    OPENROUTER_API_KEY="",
    ENVIRONMENT="development",
    DEMO_MODE="false",
)

import pytest
from fastapi.testclient import TestClient

from app import db
from app.ai import router as ai_router
from app.ai.base import Result, Source
from app.books import CatalogueEntry, Lookup
from app.config import get_config
from app.main import app

INTAKE = {
    "life_stage": "Early career",
    "happening": ["Moving somewhere new"],
    "feelings": ["Lonely", "Excited"],
    "hopes": ["Company"],
    "book_kind": "Novels",
    "note": "",
}


def chat_json(**changes) -> str:
    base = {
        "reply": "What do you miss most?",
        "quick_replies": ["My friends"],
        "ready": False,
        "distress": "none",
        "title": "A new city",
    }
    return json.dumps(base | changes)


def match_json(titles: list[str]) -> str:
    return json.dumps(
        {
            "portrait": "You are between two homes.",
            "books": [
                {
                    "title": title,
                    "author": "Ann Author",
                    "year": 2001,
                    "kind": "novel",
                    "main_character": "Mara",
                    "about": "About.",
                    "relevance": "Relevant.",
                    "why_now": "Now.",
                    "parallels": [{"theme": "Home", "yours": "Y", "theirs": "T"}],
                    "scores": {"events": 150, "feelings": 80 - i, "character": 60},
                    "heaviness": 9,
                    "content_note": "",
                    "source_ids": [1, 99],
                }
                for i, title in enumerate(titles)
            ],
        }
    )


class FakeAI:
    """Stands in for all four providers. Set .fail to make some of them break."""

    def __init__(self):
        self.calls: list[tuple[str, str, object]] = []
        self.fail: set[str] = set()
        self.chat = chat_json()
        self.titles = [f"Book {n}" for n in "ABCDEFGH"]

    def generator(self, provider: str):
        async def generate(model, api_key, request):
            self.calls.append((provider, model, request))
            if provider in self.fail:
                raise RuntimeError("secret detail that must not leak")
            if request.schema is None:
                text = "Notes about several candidate books. " * 5
            elif "reply" in request.schema["properties"]:
                text = self.chat
            else:
                prompt = request.messages[-1]["content"]
                text = match_json([t for t in self.titles if f"- {t} by" not in prompt])
            return Result(
                text=text,
                model=model,
                input_tokens=1000,
                output_tokens=100,
                sources=[Source("A review", "https://example.com/review")],
            )

        return generate


@pytest.fixture
def ai(monkeypatch):
    fake = FakeAI()
    for provider in ai_router._GENERATE:
        monkeypatch.setitem(ai_router._GENERATE, provider, fake.generator(provider))
    for name in ("anthropic", "openai"):
        monkeypatch.setattr(get_config(), f"{name}_api_key", f"{name}-key-123456")
    return fake


@pytest.fixture
def catalogue(monkeypatch):
    """Every title exists unless it is put in missing / unknown."""
    state = {"missing": set(), "unknown": set()}

    async def look_up_all(wanted):
        def one(title, author):
            for status, titles in state.items():
                if title in titles:
                    return Lookup(status)
            return Lookup("found", CatalogueEntry(1999, None, "https://x.test/1"))

        return [one(*pair) for pair in wanted]

    monkeypatch.setattr("app.recommender.look_up_all", look_up_all)
    return state


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        with db.write() as conn:
            for table in (
                "users sessions auth_attempts usage_events ai_calls settings secrets"
                " prompt_versions comparisons book_cache"
            ).split():
                conn.execute(f"DELETE FROM {table}")
        yield test_client


def sign_up(client, email="reader@example.com", **changes):
    body = {
        "name": "Reader",
        "email": email,
        "password": "correct horse",
        "secret_key": "join-the-club",
        "consent": True,
    }
    return client.post("/api/auth/signup", json=body | changes)


@pytest.fixture
def reader(client):
    assert sign_up(client).status_code == 201
    return client


@pytest.fixture
def console(client):
    login = {"username": "lab", "password": "lab-password"}
    assert client.post("/api/experimenter/login", json=login).status_code == 204
    return client


def wait_for(client, path, done=lambda body: body["status"] != "running"):
    import time

    for _ in range(100):
        body = client.get(path).json()
        if done(body):
            return body
        time.sleep(0.03)
    raise AssertionError(f"{path} did not finish: {body}")


