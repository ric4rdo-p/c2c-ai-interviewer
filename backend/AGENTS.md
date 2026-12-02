# Backend: agent rules

Read the root `AGENTS.md` first. This file adds rules specific to the backend.

## Structure

This is the recommended layout and may change as the code grows. If the code and this tree disagree, follow the code and update the tree.

```
backend/
  app/
    main.py       FastAPI app setup only
    api/          Routers plus request/response schemas. No business logic.
    core/         Settings (pydantic-settings, read from env), logging, access codes, demo login
    interview/    Session state, question selection, follow-up rules and caps
    feedback/     Rubric scoring, quote check, STAR check, filler-word count
    privacy/      PII redaction. The only module that produces RedactedText.
    providers/    Adapters for the LLM, speech-to-text, and text-to-speech
    storage/      SQLAlchemy models and repositories
  content/        Question bank, rubric, expected elements, prompts (YAML/Markdown)
  migrations/     Alembic
  tests/          Same layout as app/
```

## Layering

- Dependencies flow one way: `api` → `interview` / `feedback` → `privacy`, `providers`, `storage`. Never the reverse.
- Only `api` imports FastAPI. `interview`, `feedback`, and `privacy` are plain Python and must be testable without the web server or a network connection.
- Only `storage` touches the database. Only `providers` talk to external services.
- Each provider sits behind an interface (a `Protocol`) so it can be swapped out or faked in tests.

## PII gate

- `privacy` returns a `RedactedText` type. The LLM provider accepts only `RedactedText`, never a plain `str`. Don't add a way around this: no casts and no overloads that take raw strings.
- Redact the resume and the transcript before every LLM call, including the calls that decide follow-ups and generate feedback.
- Any change to `privacy/` must keep the redaction test suite at 100% passing and add test cases for what changed.

## Audio

- Audio arrives as a stream, goes to speech-to-text in memory, and is then discarded. Never write it to disk or temp files, even for debugging.

## LLM calls

- Load prompts from `content/`. In code, only insert values into them; don't build prompts inline.
- Request structured output and parse it into Pydantic models. If the output is invalid, retry once, then fail safely.
- Log the token count and cost of each call against the session ID.

## API

- Every endpoint has Pydantic request and response models. Don't use raw dicts.
- Error responses carry safe messages only: no stack traces or internal details.
- CORS allows only the configured frontend origin.
- The export API follows the data contract in `docs/data-contract.md`. Schema changes need approval.

## Storage

- The MVP uses SQLite. The database URL comes from env so it can switch to Postgres later, so don't use SQLite-only features.
- Every schema change goes through an Alembic migration.
- Tables hold redacted transcripts, feedback, and session metadata only.

## Style and tests

- Python 3.12 with full type hints. Ruff handles both linting and formatting.
- Tests use pytest. Unit tests mock every provider, so they need no network and cost nothing. Use fake resumes and transcripts only.

## Commands

Run these from `backend/`.

- Install: `uv sync --locked`
- Configure: copy `.env.example` to `.env` and set `ACCESS_CODES` and backend-only `OPENAI_API_KEY`
- Set up or update the database: `uv run alembic upgrade head`
- Create a demo account (C2C staff): `uv run python -m scripts.create_user`; reset a password with `--reset-password USER_ID`
- Run the server: `uv run uvicorn app.main:create_app --factory --reload`
- Demo a fake interview: `uv run python -m scripts.demo_interview` (in-process; add `--url URL --code CODE --user USER_ID` for a running server)
- Test: `uv run pytest`
- Lint: `uv run ruff check .`
- Format: `uv run ruff format .`
- New migration: `uv run alembic revision --autogenerate -m "<summary>"`

## What CI expects

CI starts running backend checks once `backend/pyproject.toml` exists. It runs:

- `uv sync --locked`, so `uv.lock` must be committed and up to date
- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pytest`, once any `tests/**/test_*.py` file exists

Keep `ruff` and `pytest` in the dev dependency group.
