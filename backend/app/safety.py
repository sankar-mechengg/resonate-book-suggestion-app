"""A keyword check that runs beside the AI's own judgement, so support still
appears if the AI is unavailable or misses something."""

import re

_CRISIS = re.compile(
    r"""
      \bsuicid(?:e|al)\b
    | \bself[\s-]?harm(?:ing|ed)?\b
    | \b(?:kill|killing|hurt|hurting|harm|harming|cut|cutting)\s+my\s?self\b
    | \b(?:end|ending|take|taking)\s+(?:my\s+(?:own\s+)?life|it\s+all)\b
    | \b(?:want|wanted|wanting|wish|going|ready|rather)\s+(?:to\s+|i\s+(?:was|were)\s+)?(?:die|dead)\b
    | \b(?:better\s+off|be\s+better)\s+(?:dead|without\s+me)\b
    | \b(?:don'?t|do\s+not|dont|no\s+longer)\s+want\s+to\s+(?:be\s+alive|exist|wake\s+up|be\s+here\s+any\s?more)\b
    | \b(?:don'?t|do\s+not|dont|no\s+longer)\s+want\s+to\s+live\b
        (?!\s+(?:in(?!\s+this\s+world)|with|at|near|on|like|by|under|together|apart|abroad|there|here|alone)\b)
    | \bno\s+(?:reason|point)\s+(?:to|in)\s+liv(?:e|ing)\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

CARING_REPLY = (
    "Thank you for telling me that. It sounds like you are carrying something very heavy, and "
    "you deserve to have a real person with you in it right now. The people listed on this "
    "screen are free to talk to, and you do not need to have the right words. The books will "
    "wait. If you want to keep talking here afterwards, I will be here."
)


def mentions_crisis(text: str) -> bool:
    return bool(_CRISIS.search(text.replace("\u2019", "'")))
