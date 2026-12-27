"""Any model on OpenRouter, through its OpenAI-compatible API."""

import openai

from .base import ProviderError, Request, Result, Source, unique_sources


BASE_URL = "https://openrouter.ai/api/v1"


async def generate(model: str, api_key: str, request: Request) -> Result:
    params: dict = {
        "model": model,
        "messages": [{"role": "system", "content": request.system}, *request.messages],
        "max_tokens": request.max_tokens,
    }
    extra: dict = {"usage": {"include": True}}
    if request.schema:
        params["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "resonate", "strict": True, "schema": request.schema},
        }
        # Only use hosts that really enforce the schema.
        extra["provider"] = {"require_parameters": True}
    if request.max_web_searches:
        extra["tools"] = [
            {
                "type": "openrouter:web_search",
                "parameters": {"max_results": 5, "max_uses": request.max_web_searches},
            }
        ]

    async with openai.AsyncOpenAI(
        api_key=api_key,
        base_url=BASE_URL,
        timeout=request.timeout,
        max_retries=request.retries,
        default_headers={"X-Title": "Resonate"},
    ) as client:
        response = await client.chat.completions.create(**params, extra_body=extra)

    # OpenRouter can report a provider failure inside a 200 reply.
    if not response.choices:
        detail = (response.model_extra or {}).get("error") or {}
        raise ProviderError(f"OpenRouter: {detail.get('message', 'empty reply')}")
    choice = response.choices[0]
    if choice.finish_reason != "stop":
        raise ProviderError(f"The model stopped early ({choice.finish_reason}).")

    sources = [
        Source(note.url_citation.title, note.url_citation.url)
        for note in choice.message.annotations or []
        if note.type == "url_citation"
    ]
    usage = response.usage
    extras = (usage.model_extra or {}) if usage else {}
    details = usage.prompt_tokens_details if usage else None
    return Result(
        text=choice.message.content or "",
        model=model,
        input_tokens=usage.prompt_tokens if usage else 0,
        output_tokens=usage.completion_tokens if usage else 0,
        cached_tokens=(details.cached_tokens or 0) if details else 0,
        web_searches=(extras.get("server_tool_use") or {}).get("web_search_requests") or 0,
        cost_usd=extras.get("cost"),
        sources=unique_sources(sources),
    )
