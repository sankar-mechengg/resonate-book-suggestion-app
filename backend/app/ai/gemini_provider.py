"""Gemini, through the Google Gen AI SDK."""

from google import genai
from google.genai import types

from .base import ProviderError, Request, Result, Source, unique_sources


async def generate(model: str, api_key: str, request: Request) -> Result:
    config = types.GenerateContentConfig(
        system_instruction=request.system,
        max_output_tokens=request.max_tokens,
    )
    if not model.startswith(("gemini-2", "gemini-1")):
        config.thinking_config = types.ThinkingConfig(
            thinking_level=types.ThinkingLevel(request.effort.upper())
        )
    if request.schema:
        config.response_mime_type = "application/json"
        config.response_json_schema = request.schema
    if request.max_web_searches:
        # Gemini has no setting for the number of searches; the prompt asks for it.
        config.tools = [types.Tool(google_search=types.GoogleSearch())]

    contents = [
        types.Content(
            role="model" if m["role"] == "assistant" else "user",
            parts=[types.Part(text=m["content"])],
        )
        for m in request.messages
    ]
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=request.timeout * 1000))
    try:
        response = await client.aio.models.generate_content(
            model=model, contents=contents, config=config
        )
    finally:
        await client.aio.aclose()

    candidate = response.candidates[0] if response.candidates else None
    if candidate is None or candidate.finish_reason != types.FinishReason.STOP:
        reason = candidate.finish_reason.name if candidate and candidate.finish_reason else "blocked"
        raise ProviderError(f"Gemini stopped early ({reason}).")

    sources: list[Source] = []
    searches = 0
    if grounding := candidate.grounding_metadata:
        searches = len(grounding.web_search_queries or [])
        for chunk in grounding.grounding_chunks or []:
            if chunk.web and chunk.web.uri:
                sources.append(Source(chunk.web.title or "", chunk.web.uri))

    usage = response.usage_metadata
    return Result(
        text=response.text or "",
        model=model,
        input_tokens=(usage.prompt_token_count or 0) if usage else 0,
        output_tokens=(
            (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0) if usage else 0
        ),
        cached_tokens=(usage.cached_content_token_count or 0) if usage else 0,
        web_searches=searches,
        sources=unique_sources(sources),
    )
