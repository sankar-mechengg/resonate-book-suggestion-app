"""GPT, through the OpenAI Responses API."""

import openai

from .base import ProviderError, Request, Result, Source, unique_sources


async def generate(model: str, api_key: str, request: Request) -> Result:
    params: dict = {
        "model": model,
        "instructions": request.system,
        "input": request.messages,
        "max_output_tokens": request.max_tokens,
        # Reader conversations are personal: do not keep them at OpenAI.
        "store": False,
    }
    if model.startswith(("gpt-5", "gpt-6")):
        params["reasoning"] = {"effort": request.effort}
    if request.schema:
        params["text"] = {
            "format": {
                "type": "json_schema",
                "name": "resonate",
                "strict": True,
                "schema": request.schema,
            }
        }
    if request.max_web_searches:
        params["tools"] = [{"type": "web_search"}]
        params["max_tool_calls"] = request.max_web_searches
        params["include"] = ["web_search_call.action.sources"]

    async with openai.AsyncOpenAI(
        api_key=api_key, timeout=request.timeout, max_retries=request.retries
    ) as client:
        response = await client.responses.create(**params)

    if response.status != "completed":
        reason = response.incomplete_details.reason if response.incomplete_details else ""
        raise ProviderError(f"GPT stopped early ({reason or response.status}).")

    cited: list[Source] = []
    consulted: list[Source] = []
    searches = 0
    for item in response.output:
        if item.type == "web_search_call":
            searches += 1
            for source in getattr(item.action, "sources", None) or []:
                if url := getattr(source, "url", None):
                    consulted.append(Source("", url))
        elif item.type == "message":
            for part in item.content:
                if part.type == "refusal":
                    raise ProviderError("GPT declined this request.")
                for note in getattr(part, "annotations", None) or []:
                    if note.type == "url_citation":
                        cited.append(Source(note.title, note.url))

    usage = response.usage
    return Result(
        text=response.output_text,
        model=model,
        input_tokens=usage.input_tokens if usage else 0,
        output_tokens=usage.output_tokens if usage else 0,
        cached_tokens=usage.input_tokens_details.cached_tokens if usage else 0,
        web_searches=searches,
        sources=unique_sources(cited + consulted),
    )
