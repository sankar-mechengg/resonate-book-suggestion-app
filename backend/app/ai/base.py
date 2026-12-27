from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Effort = Literal["low", "medium", "high"]


class ProviderError(Exception):
    """A provider answered, but not with something we can use."""


@dataclass
class Source:
    title: str
    url: str


@dataclass
class Request:
    system: str
    # [{"role": "user" | "assistant", "content": str}], ending with a user turn
    messages: list[dict[str, str]]
    schema: dict[str, Any] | None = None
    # 0 = no web search
    max_web_searches: int = 0
    max_tokens: int = 16000
    effort: Effort = "medium"
    # Seconds for one attempt, and how often the SDK may try again.
    timeout: int = 300
    retries: int = 1


@dataclass
class Result:
    text: str
    # The model that really answered; may differ from the one requested.
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    web_searches: int = 0
    # Set only when the provider reports the charge itself.
    cost_usd: float | None = None
    sources: list[Source] = field(default_factory=list)


class Provider(Protocol):
    async def generate(self, model: str, api_key: str, request: Request) -> Result: ...


def unique_sources(sources: list[Source], limit: int = 40) -> list[Source]:
    seen: dict[str, Source] = {}
    for source in sources:
        if source.url.startswith(("https://", "http://")) and source.url not in seen:
            seen[source.url] = source
    return list(seen.values())[:limit]
