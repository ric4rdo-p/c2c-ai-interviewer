# AI Interviewer backend

FastAPI runs the shared student interview with GPT-6 Luna through the OpenAI Responses API. Each answer is redacted locally before evaluation. On a provider failure the answer may be retried.

> Status: DRAFT. The question bank in `content/questions.json` is a placeholder. Use fake data only.

## Run it

Follow the [shared local setup](../README.md#getting-started) to start the API and React frontend from the same commit on main.

Copy `.env.example` to `.env` and set `ACCESS_CODES` and configure `OPENAI_API_KEY`, then create a demo account with `uv run python -m scripts.create_user`. Settings are read from `backend/.env` and from environment variables with the same names (environment variables win); see `app/core/settings.py`. A relative SQLite path such as `sqlite:///./data/interviewer.db` is always relative to `backend/`, so the server and Alembic use the same file wherever they are started from.

## Session states

`created` -> `in_progress` -> `awaiting_feedback` -> `scoring` -> `complete`. `scoring` means one request is generating feedback; if it fails, or is abandoned for 5 minutes, the session goes back to `awaiting_feedback` so it can be retried. Sessions never time out: a student can leave and come back. `complete` is final. Any request that does not fit the current state returns **409** and changes nothing. The rules live in `app/interview/state.py`.

## Endpoints

A student logs in once with an access code (from `ACCESS_CODES`), a user ID and a password (from `scripts.create_user`). All three must be right. Login sets an HttpOnly, `SameSite=Strict` cookie, and every other endpoint needs it; without a valid login they return **401**. A login lasts `LOGIN_TTL_HOURS` (8 by default), and removing a code from `ACCESS_CODES` ends every login made with it. Five wrong tries lock an account for 15 minutes. A POST whose `Origin` isn't `FRONTEND_ORIGIN` returns **403**.

A student can only reach their own sessions: anyone else's return **404**, the same as a session that doesn't exist. Sessions are filed under a hash of the user ID. Passwords, login tokens and access codes are stored only as hashes and never logged.

This login is for the demo only. HireWheel is the long-term login; it replaces `app/core/login.py`, and the rest of the app only sees the opaque student ID.

| Method and path | Purpose |
| --- | --- |
| `POST /auth/login` | Body `{access_code, user_id, password}`. Sets the login cookie. One 401 message for any wrong part, so it never says which. |
| `POST /auth/logout` | Ends the login and clears the cookie. |
| `GET /auth/me` | `{user_id}` when logged in, else 401. Lets a page refresh stay logged in. |
| `POST /sessions` | Start an interview. No body. Returns the session ID and first question. If the student has an unfinished interview, returns that one instead (`200`, `resumed: true`) with the question they were on. |
| `GET /sessions/{id}` | Current state and progress. |
| `POST /sessions/{id}/answers` | Submit a text answer. Returns the next question or follow-up, or `end`. |
| `POST /sessions/{id}/answers/stream` | Submit text and the expected turn count. Streams interviewer previews followed by the saved result. |
| `POST /sessions/{id}/end` | Finish early. Moves to `awaiting_feedback`. |
| `POST /sessions/{id}/feedback` | Generate feedback once the interview has ended, and move to `complete`. Repeated requests return the saved report. Pass `?retry_missing=true` to retry only missing scores when `feedback.can_retry` is true. 409 if the interview has not ended or another request is already scoring it. |
| `GET /sessions/{id}/feedback` | Read feedback that was already generated. Changes nothing. 409 until it exists. |

Errors: 401 not logged in or wrong login details, 403 a POST from another origin, 404 unknown session, 409 action not allowed in the current state or the session was changed by another request at the same moment (reload and retry), 422 invalid request, 503 the answer could not be processed (redaction failed; nothing was stored, so the student can send it again).

## Hosted evaluation

The interview uses the OpenAI Responses API with `gpt-6-luna`. Set `OPENAI_API_KEY` in the backend environment or `backend/.env` before starting the server.

Each accepted answer and its verified feedback are saved together. Session feedback shows
the highest demonstrated level per dimension, evidence from turns at that level, and coaching
from the latest answer for each question. For eligible follow-ups, one streamed response supplies both the interviewer’s question and the rubric. The browser can display the question and accept a draft as scoring finishes. If a score is missed, the report retries it at wrap-up and offers a manual retry if needed.

## PII redaction

`redact(text)` in `app/privacy/redaction.py` uses Presidio with spaCy's `en_core_web_lg` model plus custom rules in `app/privacy/detection.py`. Each detected span is replaced with a label such as `<PERSON>`, `<EMAIL>` or `<SCHOOL>`. It runs locally and makes no network calls.

- **Fails closed.** If detection errors, the result is marked `uncertain` and holds none of the original text. The interview then refuses the answer (503) and keeps the question open, so nothing is lost.
- **Answers and resumes are handled differently.** `redact(text, kind="resume")` adds resume-layout rules: a Title-Case line near the top is taken as the name, and name matches ignore case. Interview answers use `kind="answer"`, where those rules would erase ordinary words.
- **Tech terms** that the model mistakes for names (`Docker`, `asyncio`) are kept through `content/redaction_allow_list.txt`. Terms that are also common names (Julia, Ruby, Swift) are left off on purpose, so they get redacted.
- **Tests** run on 180 fake resumes with answer keys in `tests/privacy/fixtures/` plus fake interview answers. Every PII item must be caught. Any change to `app/privacy/` must keep them all passing and add a case for the change.
- The first call loads the model, which takes a few seconds. After that, a resume takes about 20 to 30 ms.

## Cost per session

Every LLM call is priced from `content/llm_prices.json` (USD per million tokens; GPT-6 Luna is $0.10 in, $0.50 out as of 2026-11-30) and logged against the session ID with its token counts. Text is never logged.

- After each LLM call, call `service.record_llm_call(session, result, purpose)` inside the service step that made it, so the cost is saved with the session.
- The shared model and question limits live in `app/interview/plan.py`. Local environment files configure credentials, storage and server access. The API checks that Luna has a price before accepting interviews.
- Cost is not shown to students. It is in the `llm_calls` table, and the total is logged when a session completes.

## Rules built in

- `redact()` runs on every answer before anything else sees it. The LLM provider accepts only `RedactedText` with status `ok`.
- Feedback quotes that are not word for word in the transcript are removed before storing.
- Logs contain session IDs, state changes and login event names only. Passwords, login tokens, access codes and typed user IDs are never logged; the database holds only their hashes.
- Two requests at the same moment can't overwrite each other: each save checks the session's version number and is refused if another request saved first. The database also allows only one unfinished session per student. Both hold across several server processes.
- The demo has three main questions and one optional follow-up per question, for up to six answers.
- Only `app/storage/` touches the database. It has three tables: `sessions` (one row per interview, feedback as JSON, a version number), `turns` (one row per question and its redacted answer, keyed by session and turn number, indexed by `question_id`) and `llm_calls` (one row per LLM call with tokens and cost). Times are stored in UTC.

## Not built yet

Voice, authentication through HireWheel (the demo login stands in for it), and the one-interview-per-day limit.
