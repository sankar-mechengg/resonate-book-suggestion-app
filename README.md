# Resonate

**Find books whose main character is living through what you are living through.**

A reader answers four quick questions, then has a short conversation about what is
happening in their life. An AI researches the web for books with a matching main
character, checks that each book is real, and presents five of them. For each one it
explains what the book is about, how it meets the reader's life, and why now.

## Run it on your computer

You need [Python 3.11+](https://www.python.org/downloads/) and [Node.js 22+](https://nodejs.org/).

```powershell
.\run.ps1
```

The first run installs everything and creates `backend\.env` with random secrets. Open
that file to:

- add at least one AI key (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` or `OPENROUTER_API_KEY`)
- find your `SIGNUP_SECRET_KEY` (readers need it to join) and your console login

Then stop with Ctrl+C and run it again.

| Command | What it does |
|---|---|
| `.\run.ps1` | Starts the app and opens the browser |
| `.\run.ps1 -Demo` | The same with simulated AI replies. No key, no cost |
| `.\run.ps1 -Test` | Runs the backend tests, frontend lint and frontend build |

If Windows blocks the script, allow scripts for this window only:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

To put it online, follow [Deployment.md](Deployment.md).

## What is in it

**For readers**
- Sign-up with a shared secret key, then email and password
- Four tap questions, then a conversation that adapts to the answers
- Five books with a resonance score, a "your life / their story" comparison, and content notes
- Swap a single book, or ask for five different ones
- A reading list, and share links that show the books but nothing personal
- Light and dark themes, on phone and desktop

**For the experimenter**, at `/experimenter`
- Separate model lists for conversation and book search, tried in order with automatic fallback
- API keys and the sign-up key, from the environment or replaced from the console (stored encrypted)
- Prompt editor with version history
- Cost, tokens, reply times and errors for every AI call
- The same reader profile run through up to four models side by side
- Daily limits per reader and overall, including a spending cap
- Readers' conversations, password resets, and pausing accounts

## How a book search works

1. **Research.** The model searches the web for books that fit and writes notes on about twelve.
2. **Matching.** A second call picks the best from those notes and writes to the reader.
3. **Checking.** Each title and author is looked up in Open Library and Google Books. A book
   that Open Library does not know is dropped, and a second round fills the gaps.
4. The five strongest matches are shown. The resonance score is the AI's own estimate.

If a model fails, declines or takes too long, the next one in the list takes over.

## Privacy and wellbeing

- Readers are told at sign-up that the experimenter can read their conversations, and that
  their words are sent to an AI provider. They can delete a conversation or their account.
- Claude Opus 5.6, the default model, requires Anthropic to keep request data for 30 days. Choose
  another model in the console if that does not suit you.
- If a reader seems to be in crisis, the app pauses the books and shows helplines first. Both a
  keyword check and the AI watch for this. These safety rules cannot be edited in the console.
  They will not catch everything: Resonate is not a crisis service.

## Folders

```
backend/     Python + FastAPI
  app/ai/        one file per AI provider, prompts, prices, fallback
  app/routes/    the API
  tests/
database/    SQL migrations, applied automatically at start
frontend/    Next.js + Tailwind
Dockerfile   backend image for Railway
run.ps1      starts everything locally
```

The browser only talks to the frontend, which passes `/api` on to the backend. Logins are
therefore ordinary first-party cookies, and there is no CORS to configure.

## Good to know

- **Prices change.** The list prices behind the cost estimates are in `backend/app/ai/catalog.py`.
  Models not listed there are counted at a deliberately high rate, so the spending cap still works.
- **New models** need no code change. Type the model name in the console and press Test.
- **Google Books** often refuses requests without a key. Everything works without it, but a free
  `GOOGLE_BOOKS_API_KEY` finds more covers.
