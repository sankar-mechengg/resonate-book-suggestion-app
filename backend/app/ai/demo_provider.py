"""Simulated replies for DEMO_MODE. No network calls, no cost, no real AI.

The books are real; the text about them is general rather than personal.
"""

import asyncio
import json

from .base import Request, Result

_QUESTIONS = [
    (
        "Thank you for starting there. That is a lot to be holding at once, and it makes sense"
        " that it does not feel tidy. What part of it has been on your mind most this week?",
        ["The uncertainty", "What other people expect", "Feeling alone in it"],
    ),
    (
        "I can hear that. When it is at its loudest, what do you find yourself doing: pushing"
        " through, going quiet, or something else?",
        ["Pushing through", "Going quiet", "Talking to someone"],
    ),
    (
        "That tells me something about how you meet things. If this chapter went well, what would"
        " be different a year from now?",
        ["I would feel steady", "I would have decided", "I would be somewhere new"],
    ),
]
_READY = (
    "I think I understand the shape of it now: something is changing, and you are trying to stay"
    " yourself while it does. I can look for your five books, or we can keep talking."
)

_BOOKS = [
    ("The Midnight Library", "Matt Haig", 2020, "novel", "Nora Seed", 3,
     "Nora finds a library where each book is a life she could have lived, and starts trying them on.",
     "Contains discussion of suicide and depression"),
    ("Crossing to Safety", "Wallace Stegner", 1987, "novel", "Larry Morgan", 2,
     "Two couples meet as young academics and stay friends through ambition, illness and time.", ""),
    ("Wild", "Cheryl Strayed", 2012, "memoir", "Cheryl Strayed", 3,
     "After losing her mother and her marriage, Cheryl walks the Pacific Crest Trail alone.",
     "Contains grief and drug use"),
    ("The Remains of the Day", "Kazuo Ishiguro", 1989, "novel", "Stevens", 3,
     "An English butler takes a short motoring trip and looks back at what duty has cost him.", ""),
    ("Stoner", "John Williams", 1965, "novel", "William Stoner", 4,
     "A farm boy falls in love with literature and lives a quiet, stubborn life as a teacher.", ""),
    ("The Housekeeper and the Professor", "Yoko Ogawa", 2003, "novel", "The housekeeper", 2,
     "A housekeeper and her son befriend a mathematician whose memory lasts eighty minutes.", ""),
    ("A Man Called Ove", "Fredrik Backman", 2012, "novel", "Ove", 3,
     "A rigid, grieving widower is pulled back into life by the family who move in next door.",
     "Contains suicide attempts"),
    ("Brooklyn", "Colm Tóibín", 2009, "novel", "Eilis Lacey", 2,
     "A young woman leaves small-town Ireland for New York and has to decide where home is.", ""),
    ("When Breath Becomes Air", "Paul Kalanithi", 2016, "memoir", "Paul Kalanithi", 5,
     "A neurosurgeon near the end of his training becomes a patient and asks what makes a life.",
     "Contains terminal illness and death"),
    ("The Namesake", "Jhumpa Lahiri", 2003, "novel", "Gogol Ganguli", 2,
     "The son of Bengali immigrants grows up between two worlds and a name he did not choose.", ""),
    ("Educated", "Tara Westover", 2018, "memoir", "Tara Westover", 4,
     "Raised off the grid, Tara teaches herself enough to leave and pays for it with her family.",
     "Contains family violence"),
    ("Convenience Store Woman", "Sayaka Murata", 2016, "novel", "Keiko Furukura", 2,
     "Keiko is content working in a shop, and everyone around her insists she should want more.", ""),
    ("Less", "Andrew Sean Greer", 2017, "novel", "Arthur Less", 1,
     "A struggling novelist accepts every invitation he can to avoid an old lover's wedding.", ""),
    ("The Elegance of the Hedgehog", "Muriel Barbery", 2006, "novel", "Renée Michel", 3,
     "A Paris concierge hides a brilliant inner life until two neighbours begin to notice.",
     "Contains discussion of suicide"),
]  # fmt: skip


def _chat(request: Request) -> dict:
    replies = sum(m["role"] == "user" for m in request.messages) - 1
    ready = replies >= len(_QUESTIONS)
    reply, quick = (_READY, []) if ready else _QUESTIONS[replies]
    return {
        "reply": reply,
        "quick_replies": quick,
        "ready": ready,
        "distress": "none",
        "title": "A chapter still being written",
    }


def _match(request: Request) -> dict:
    context = request.messages[-1]["content"]
    care = "CARE:" in context
    books = [
        b
        for b in _BOOKS
        if f"- {b[0]} by" not in context and not (care and "suicide" in b[7].lower())
    ]
    return {
        "portrait": (
            "You are in the middle of a change that has not finished arriving. Part of you is"
            " already leaning towards what comes next, and part of you is still saying goodbye."
        ),
        "books": [
            {
                "title": title,
                "author": author,
                "year": year,
                "kind": kind,
                "main_character": character,
                "about": about,
                "relevance": f"{character} is also trying to work out who to be when the old"
                " answers stop fitting. (Demo text: a real AI provider writes this from your"
                " own conversation.)",
                "why_now": "You are close enough to the question to feel it, and far enough"
                " in to be curious about someone else's answer.",
                "parallels": [
                    {
                        "theme": "Change",
                        "yours": "Something in your life is shifting before you feel ready.",
                        "theirs": f"{character} is pushed out of a settled life early on.",
                    },
                    {
                        "theme": "Feeling",
                        "yours": "You are holding two feelings that do not agree.",
                        "theirs": "The story refuses to choose between regret and hope.",
                    },
                    {
                        "theme": "Hope",
                        "yours": "You want to feel steady again.",
                        "theirs": f"{character} finds steadiness somewhere unexpected.",
                    },
                ],
                "scores": {
                    "events": 88 - i * 5,
                    "feelings": 92 - i * 4,
                    "character": 80 - i * 3,
                },
                "heaviness": heaviness,
                "content_note": note,
                "source_ids": [],
            }
            for i, (title, author, year, kind, character, heaviness, about, note) in enumerate(
                books[:8]
            )
        ],
    }


async def generate(model: str, api_key: str, request: Request) -> Result:
    await asyncio.sleep(0.9)
    if request.schema is None:
        text = "Demo research notes. " * 10
    elif "reply" in request.schema["properties"]:
        text = json.dumps(_chat(request))
    else:
        text = json.dumps(_match(request))
    return Result(text=text, model=model, cost_usd=0.0)
