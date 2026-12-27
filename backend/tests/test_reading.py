import json

import pytest

from app import db

from .conftest import INTAKE, chat_json, sign_up, wait_for


def start(client) -> dict:
    response = client.post("/api/conversations", json=INTAKE)
    assert response.status_code == 201, response.text
    return response.json()


def say(client, conversation, text="I moved in March."):
    return client.post(f"/api/conversations/{conversation['id']}/messages", json={"content": text})


def search(client, conversation, feedback=""):
    path = f"/api/conversations/{conversation['id']}/recommendations"
    response = client.post(path, json={"feedback": feedback})
    assert response.status_code == 202, response.text
    return wait_for(client, f"/api/recommendations/{response.json()['id']}")


def test_conversation_flow(reader, ai):
    conversation = start(reader)
    assert conversation["title"] == "A new city"
    assert conversation["messages"][0]["quick_replies"] == ["My friends"]
    assert not conversation["can_search"]

    ai.chat = chat_json(ready=True)
    after = say(reader, conversation).json()
    assert [m["role"] for m in after["messages"]] == ["assistant", "user", "assistant"]
    assert after["ready"] and after["can_search"]
    # The guide is given the opening answers and the whole history.
    sent = ai.calls[-1][2].messages
    assert "Moving somewhere new" in sent[0]["content"]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]


def test_falls_back_to_the_next_provider(reader, ai):
    ai.fail = {"anthropic"}
    start(reader)
    assert [c[0] for c in ai.calls] == ["anthropic", "openai"]
    with db.read() as conn:
        rows = conn.execute("SELECT * FROM ai_calls ORDER BY id").fetchall()
    assert [(r["status"], r["fallback_index"]) for r in rows] == [("error", 0), ("ok", 1)]
    assert "secret" not in rows[0]["error"]


def test_failed_message_is_not_saved_or_counted(reader, ai):
    conversation = start(reader)
    ai.fail = {"anthropic", "openai"}
    assert say(reader, conversation).status_code == 503
    now = reader.get(f"/api/conversations/{conversation['id']}").json()
    assert len(now["messages"]) == 1
    assert reader.get("/api/auth/me").json()["remaining"]["messages"] == 59


@pytest.mark.parametrize("provider_down", [False, True])
def test_crisis_shows_support_and_pauses_books(reader, ai, provider_down):
    conversation = start(reader)
    say(reader, conversation)
    if provider_down:
        ai.fail = {"anthropic", "openai"}
    after = say(reader, conversation, "Some days I don’t want to be alive").json()
    assert after["support_state"] == "active" and not after["can_search"]
    assert "real person" in after["messages"][-1]["content"]
    path = f"/api/conversations/{conversation['id']}"
    assert reader.post(f"{path}/recommendations", json={}).status_code == 409
    after = reader.post(f"{path}/support/acknowledge", json={}).json()
    assert after["support_state"] == "acknowledged" and after["can_search"]


def test_crisis_noticed_by_the_ai_alone(reader, ai):
    conversation = start(reader)
    ai.chat = chat_json(distress="crisis", ready=True)
    after = say(reader, conversation, "I have been giving my things away.").json()
    assert after["support_state"] == "active" and not after["ready"]


def test_five_verified_books_strongest_first(reader, ai, catalogue):
    catalogue["missing"] = {"Book A"}
    conversation = start(reader)
    say(reader, conversation)
    result = search(reader, conversation)
    assert result["status"] == "done", result["error"]
    assert [b["title"] for b in result["books"]] == [f"Book {c}" for c in "BCDEF"]
    book = result["books"][0]
    assert book["scores"]["events"] == 100 and book["heaviness"] == 5
    assert book["year"] == 1999 and book["verified"]
    # Source 99 does not exist, so only the real link survives.
    assert [s["url"] for s in book["sources"]] == ["https://example.com/review"]


def test_searches_again_when_too_few_books_are_real(reader, ai, catalogue):
    ai.titles = ["Book A", "Book B", "Book C", "Fake 1", "Fake 2"]
    catalogue["missing"] = {"Fake 1", "Fake 2"}
    conversation = start(reader)
    say(reader, conversation)
    ai.calls.clear()
    # The second round finds nothing new, so the real books from the first are kept.
    result = search(reader, conversation)
    assert [b["title"] for b in result["books"]] == ["Book A", "Book B", "Book C"]
    assert "- Fake 1 by" in ai.calls[2][2].messages[-1]["content"]


def test_unreachable_catalogue_books_are_labelled(reader, ai, catalogue):
    catalogue["unknown"] = set(ai.titles)
    conversation = start(reader)
    say(reader, conversation)
    result = search(reader, conversation)
    assert len(result["books"]) == 5
    assert not any(b["verified"] for b in result["books"])


def test_failed_search_gives_the_use_back(reader, ai, catalogue):
    conversation = start(reader)
    say(reader, conversation)
    ai.fail = {"anthropic", "openai"}
    result = search(reader, conversation)
    assert result["status"] == "failed" and "secret" not in result["error"]
    assert reader.get("/api/auth/me").json()["remaining"]["searches"] == 3


def test_refine_swap_save_and_share(reader, ai, catalogue):
    ai.titles = [f"Book {n}" for n in "ABCDEFGHIJKLMNOP"]
    conversation = start(reader)
    say(reader, conversation)
    first = search(reader, conversation)
    second = search(reader, conversation, "Something lighter")
    before = {b["title"] for b in first["books"]}
    assert not before & {b["title"] for b in second["books"]}

    book = second["books"][2]
    path = f"/api/recommendations/{second['id']}"
    reader.post(f"{path}/books/{book['id']}/swap", json={"reason": "Already read it"})
    after = wait_for(reader, path, lambda b: b["swap"]["status"] != "running")
    assert after["swap"]["status"] == "done", after["swap"]
    titles = [b["title"] for b in after["books"]]
    assert len(titles) == 5 and book["title"] not in titles and titles[2] not in before

    kept = after["books"][0]
    reader.post("/api/reading-list", json={"book_id": kept["id"]})
    reader.post("/api/reading-list", json={"book_id": kept["id"]})
    shelf = reader.get("/api/reading-list").json()
    assert len(shelf) == 1
    change = reader.patch(f"/api/reading-list/{shelf[0]['id']}", json={"status": "finished"})
    assert change.status_code == 200
    assert reader.get(path).json()["books"][0]["saved"]
    assert reader.delete(f"/api/reading-list/by-key/{kept['key']}").status_code == 204
    assert reader.get("/api/reading-list").json() == []

    token = reader.post(f"{path}/share", json={}).json()["share_token"]
    reader.cookies.clear()
    shared = reader.get(f"/api/shared/{token}")
    text = json.dumps(shared.json())
    assert len(shared.json()["books"]) == 5
    for private in ("Relevant.", "between two homes", "yours", "A new city"):
        assert private not in text


def test_daily_limits_survive_deleting_the_conversation(reader, ai, catalogue):
    for _ in range(3):
        conversation = start(reader)
        say(reader, conversation)
        assert search(reader, conversation)["status"] == "done"
        reader.delete(f"/api/conversations/{conversation['id']}")
    conversation = start(reader)
    say(reader, conversation)
    path = f"/api/conversations/{conversation['id']}/recommendations"
    assert reader.post(path, json={}).status_code == 429


def test_readers_cannot_see_each_other(reader, ai, catalogue):
    conversation = start(reader)
    say(reader, conversation)
    result = search(reader, conversation)
    assert sign_up(reader, email="other@example.com").status_code == 201
    book = result["books"][0]["id"]
    base, books = f"/api/conversations/{conversation['id']}", f"/api/recommendations/{result['id']}"
    assert reader.get(base).status_code == 404
    assert say(reader, conversation).status_code == 404
    assert reader.delete(base).status_code == 404
    assert reader.get(books).status_code == 404
    assert reader.post(f"{books}/share", json={}).status_code == 404
    assert reader.post(f"{books}/books/{book}/swap", json={"reason": "x"}).status_code == 404
    assert reader.post("/api/reading-list", json={"book_id": book}).status_code == 404


def test_without_any_key_the_reader_gets_a_clear_message(reader):
    response = reader.post("/api/conversations", json=INTAKE)
    assert response.status_code == 503 and "not connected" in response.json()["detail"]
