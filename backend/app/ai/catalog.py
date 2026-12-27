"""Model suggestions for the console, and list prices for cost estimates.

Prices: USD per million tokens (input, output), checked 27 December 2026.
A model that is not listed still works; its cost is estimated at the cautious
UNKNOWN price so that the daily spending cap keeps protecting you.
"""

PRICES: dict[str, dict[str, tuple[float, float]]] = {
    "anthropic": {
        "claude-opus-5-6": (4, 20),
        "claude-sonnet-5-6": (2, 10),
        "claude-haiku-5-5": (0.1, 0.5),
        "claude-fable-5-2": (8, 40),
        "claude-opus-5-5": (4, 20),
        "claude-sonnet-5-5": (2, 10),
    },
    "openai": {
        "gpt-6.3-astra": (8, 40),
        "gpt-6.2-astra": (8, 40),
        "gpt-6.2-sol": (2, 10),
        "gpt-6.1-terra": (1, 5),
        "gpt-6-luna": (0.1, 0.5),
    },
    "gemini": {
        "gemini-4-carbon": (4, 20),
        "gemini-4-neon": (3, 15),
        "gemini-helium": (1.5, 7.5),
        "gemini-4-hydrogen": (1.5, 7.5),
        # Introductory price of half this ends on 31 December 2026.
        "gemini-3.8-flash": (1.5, 7.5),
        "gemini-3.5-flash-lite": (0.3, 2.5),
    },
    # OpenRouter reports the real charge with each reply; these are suggestions.
    "openrouter": {
        "anthropic/claude-sonnet-5.6": (2, 10),
        "anthropic/claude-opus-5.6": (4, 20),
        "openai/gpt-6.2-sol": (2, 10),
        "google/gemini-4-neon": (3, 15),
        "deepseek/deepseek-v4.1-flash": (0.05, 0.24),
        "mistralai/mistral-large-4-0": (0.7, 2.1),
    },
}
UNKNOWN = (10.0, 50.0)

# USD per web search.
SEARCH_PRICE = {"anthropic": 0.01, "openai": 0.01, "gemini": 0.014, "openrouter": 0.007}


def estimate(
    provider: str, model: str, input_tokens: int, output_tokens: int, web_searches: int
) -> tuple[float, str]:
    """(cost, basis). Cached input is charged at the full rate here, so real
    bills are the same or lower."""
    price = PRICES.get(provider, {}).get(model)
    rate_in, rate_out = price or UNKNOWN
    cost = (input_tokens * rate_in + output_tokens * rate_out) / 1_000_000
    cost += web_searches * SEARCH_PRICE.get(provider, 0.014)
    return cost, "listed" if price else "assumed"
