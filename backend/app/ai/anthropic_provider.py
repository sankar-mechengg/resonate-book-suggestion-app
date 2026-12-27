"""Claude, through the official Anthropic SDK."""

import anthropic

from .base import ProviderError, Request, Result, Source, unique_sources

# Models that accept a server-side fallback when a safety classifier declines.
_SERVER_FALLBACK = (
    "claude-opus-5-6",
    "claude-opus-5-5",
    "claude-opus-5",
    "claude-sonnet-5-6",
    "claude-sonnet-5-5",
    "claude-fable-5",
)
# Older generations that reject the effort setting.
_NO_EFFORT = ("claude-haiku-4", "claude-sonnet-4-5", "claude-3")
_MAX_RESUMES = 4


async def generate(model: str, api_key: str, request: Request) -> Result:
    params: dict = {
        "model": model,
        "max_tokens": request.max_tokens,
        "system": request.system,
        "messages": list(request.messages),
        "cache_control": {"type": "ephemeral"},
    }
    output_config: dict = {}
    if not model.startswith(_NO_EFFORT):
        output_config["effort"] = request.effort
    if request.schema:
        output_config["format"] = {"type": "json_schema", "schema": request.schema}
    if output_config:
        params["output_config"] = output_config
    if request.max_web_searches:
        params["tools"] = [
            {
                "type": "web_search_20260318",
                "name": "web_search",
                "max_uses": request.max_web_searches,
            }
        ]
    if model.startswith(_SERVER_FALLBACK):
        params["betas"] = ["server-side-fallback-2026-07-01"]
        params["fallbacks"] = "default"

    result = Result(text="", model=model)
    texts: list[str] = []
    sources: list[Source] = []

    async with anthropic.AsyncAnthropic(
        api_key=api_key, timeout=request.timeout, max_retries=request.retries
    ) as client:
        for _ in range(_MAX_RESUMES + 1):
            async with client.beta.messages.stream(**params) as stream:
                message = await stream.get_final_message()

            result.model = message.model or model
            usage = message.usage
            cached = usage.cache_read_input_tokens or 0
            result.input_tokens += (
                usage.input_tokens + cached + (usage.cache_creation_input_tokens or 0)
            )
            result.cached_tokens += cached
            result.output_tokens += usage.output_tokens
            if usage.server_tool_use:
                result.web_searches += usage.server_tool_use.web_search_requests or 0

            for block in message.content:
                if block.type == "text":
                    texts.append(block.text)
                    for citation in block.citations or []:
                        if citation.type == "web_search_result_location":
                            sources.append(Source(citation.title or "", citation.url))
                elif block.type == "web_search_tool_result" and isinstance(block.content, list):
                    sources += [Source(item.title or "", item.url) for item in block.content]

            if message.stop_reason != "pause_turn":
                break
            # A long search paused; sending the turn back lets it carry on.
            params["messages"] = [
                *params["messages"],
                {"role": "assistant", "content": message.content},
            ]
            if message.container:
                params["container"] = message.container.id

    if message.stop_reason != "end_turn":
        raise ProviderError(f"Claude stopped early ({message.stop_reason}).")
    # With a schema the answer is the last text block; otherwise join the parts.
    result.text = texts[-1] if request.schema and texts else "".join(texts)
    result.sources = unique_sources(sources)
    return result
