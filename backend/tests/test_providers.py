"""Runs each real SDK against a local stand-in server, so request building and
reply parsing are checked without a key or any cost."""

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.ai import anthropic_provider, gemini_provider, openai_provider, openrouter_provider
from app.ai.base import ProviderError, Request
from app.ai.prompts import CHAT_SCHEMA

SEARCH = Request("Be kind.", [{"role": "user", "content": "Find books"}], max_web_searches=3)
CHAT = Request(
    "Be kind.",
    [
        {"role": "user", "content": "Hi"},
        {"role": "assistant", "content": "Hello"},
        {"role": "user", "content": "I moved"},
    ],
    schema=CHAT_SCHEMA,
    effort="low",
)


@pytest.fixture
def server(monkeypatch):
    state = {"seen": [], "reply": None, "type": "application/json"}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            state["seen"].append((self.path, dict(self.headers), body))
            data = state["reply"].encode()
            self.send_response(200)
            self.send_header("content-type", state["type"])
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{http.server_port}"
    yield state
    http.shutdown()


def anthropic_stream(blocks, stop="end_turn"):
    events = [
        {
            "type": "message_start",
            "message": {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-opus-5-6",
                "content": [],
                "stop_reason": None,
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 1},
            },
        }
    ]
    for i, block in enumerate(blocks):
        start = block | ({"text": "", "citations": None} if block["type"] == "text" else {})
        events.append({"type": "content_block_start", "index": i, "content_block": start})
        if block["type"] == "text":
            delta = {"type": "text_delta", "text": block["text"]}
            events.append({"type": "content_block_delta", "index": i, "delta": delta})
        events.append({"type": "content_block_stop", "index": i})
    events += [
        {
            "type": "message_delta",
            "delta": {"stop_reason": stop, "stop_sequence": None},
            "usage": {"output_tokens": 20, "server_tool_use": {"web_search_requests": 2}},
        },
        {"type": "message_stop"},
    ]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


def test_anthropic(server, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", server["url"])
    server["type"] = "text/event-stream"
    server["reply"] = anthropic_stream(
        [
            {
                "type": "web_search_tool_result",
                "tool_use_id": "srvtoolu_1",
                "content": [
                    {
                        "type": "web_search_result",
                        "title": "Review",
                        "url": "https://example.com/a",
                        "encrypted_content": "x",
                        "page_age": None,
                    }
                ],
            },
            {"type": "text", "text": "Notes."},
        ]
    )
    result = asyncio.run(anthropic_provider.generate("claude-opus-5-6", "k", SEARCH))
    assert result.text == "Notes." and result.web_searches == 2
    assert [s.url for s in result.sources] == ["https://example.com/a"]
    _, headers, body = server["seen"][0]
    assert body["tools"][0]["type"] == "web_search_20260318" and body["tools"][0]["max_uses"] == 3
    assert body["fallbacks"] == "default" and "temperature" not in body
    assert "server-side-fallback" in {k.lower(): v for k, v in headers.items()}["anthropic-beta"]

    asyncio.run(anthropic_provider.generate("claude-haiku-5-5", "k", CHAT))
    body = server["seen"][1][2]
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"]["schema"]["additionalProperties"] is False
    assert "fallbacks" not in body and "tools" not in body

    server["reply"] = anthropic_stream([], stop="refusal")
    with pytest.raises(ProviderError, match="refusal"):
        asyncio.run(anthropic_provider.generate("claude-opus-5-6", "k", CHAT))


def test_openai(server, monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", server["url"])
    reply = {
        "id": "resp_1",
        "object": "response",
        "created_at": 1,
        "model": "gpt-6.2-sol",
        "status": "completed",
        "output": [
            {
                "id": "ws_1",
                "type": "web_search_call",
                "status": "completed",
                "action": {
                    "type": "search",
                    "query": "q",
                    "sources": [{"type": "url", "url": "https://example.com/b"}],
                },
            },
            {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": "Notes.",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://example.com/a",
                                "title": "A",
                                "start_index": 0,
                                "end_index": 1,
                            }
                        ],
                    }
                ],
            },
        ],
        "usage": {
            "input_tokens": 10,
            "output_tokens": 5,
            "total_tokens": 15,
            "input_tokens_details": {"cached_tokens": 4},
            "output_tokens_details": {"reasoning_tokens": 1},
        },
    }
    server["reply"] = json.dumps(reply)
    result = asyncio.run(openai_provider.generate("gpt-6.2-sol", "k", SEARCH))
    assert result.text == "Notes." and result.web_searches == 1 and result.cached_tokens == 4
    assert [s.url for s in result.sources] == ["https://example.com/a", "https://example.com/b"]
    body = server["seen"][0][2]
    assert body["store"] is False and body["tools"] == [{"type": "web_search"}]

    asyncio.run(openai_provider.generate("gpt-6.2-sol", "k", CHAT))
    assert server["seen"][1][2]["text"]["format"]["strict"] is True

    server["reply"] = json.dumps(
        reply | {"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}}
    )
    with pytest.raises(ProviderError, match="max_output_tokens"):
        asyncio.run(openai_provider.generate("gpt-6.2-sol", "k", CHAT))


def test_gemini(server, monkeypatch):
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", server["url"])
    reply = {
        "candidates": [
            {
                "content": {"role": "model", "parts": [{"text": "Notes."}]},
                "finishReason": "STOP",
                "groundingMetadata": {
                    "webSearchQueries": ["one", "two"],
                    "groundingChunks": [{"web": {"uri": "https://example.com/a", "title": "A"}}],
                },
            }
        ],
        "usageMetadata": {
            "promptTokenCount": 10,
            "candidatesTokenCount": 5,
            "thoughtsTokenCount": 7,
            "totalTokenCount": 22,
        },
    }
    server["reply"] = json.dumps(reply)
    result = asyncio.run(gemini_provider.generate("gemini-4-neon", "k", SEARCH))
    assert (result.text, result.web_searches, result.output_tokens) == ("Notes.", 2, 12)
    assert result.sources[0].url == "https://example.com/a"
    assert server["seen"][0][2]["tools"] == [{"googleSearch": {}}]

    asyncio.run(gemini_provider.generate("gemini-3.8-flash", "k", CHAT))
    body = server["seen"][1][2]
    assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert body["generationConfig"]["thinkingConfig"] == {"thinking_level": "LOW"}

    server["reply"] = json.dumps({"candidates": [{"finishReason": "SAFETY"}]})
    with pytest.raises(ProviderError, match="SAFETY"):
        asyncio.run(gemini_provider.generate("gemini-4-neon", "k", CHAT))


def test_openrouter(server, monkeypatch):
    monkeypatch.setattr(openrouter_provider, "BASE_URL", server["url"])
    reply = {
        "id": "gen-1",
        "object": "chat.completion",
        "created": 1,
        "model": "some/model",
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {
                    "role": "assistant",
                    "content": "Notes.",
                    "annotations": [
                        {
                            "type": "url_citation",
                            "url_citation": {
                                "url": "https://example.com/a",
                                "title": "A",
                                "start_index": 0,
                                "end_index": 1,
                            },
                        }
                    ],
                },
            }
        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "total_tokens": 15,
            "cost": 0.0123,
            "server_tool_use": {"web_search_requests": 2},
        },
    }
    server["reply"] = json.dumps(reply)
    result = asyncio.run(openrouter_provider.generate("some/model", "k", SEARCH))
    assert (result.text, result.cost_usd, result.web_searches) == ("Notes.", 0.0123, 2)
    assert result.sources[0].url == "https://example.com/a"
    assert server["seen"][0][2]["tools"][0]["type"] == "openrouter:web_search"

    asyncio.run(openrouter_provider.generate("some/model", "k", CHAT))
    body = server["seen"][1][2]
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["provider"] == {"require_parameters": True}

    server["reply"] = json.dumps({"error": {"code": 502, "message": "Upstream is down"}})
    with pytest.raises(ProviderError, match="Upstream is down"):
        asyncio.run(openrouter_provider.generate("some/model", "k", CHAT))
