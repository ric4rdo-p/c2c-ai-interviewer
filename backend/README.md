# AI Interviewer: backend skeleton

A runnable skeleton of the AI Interviewer backend. Every endpoint exists and returns **placeholder** answers, and session state is tracked for real. PII redaction is real. The rest of the logic (LLM analysis, follow-up rules, rubric scoring) plugs in later through fixed stub functions.

> Status: DRAFT. The question bank in `content/questions.json` is a placeholder. Use fake data only.

## Run it

The commands are in [AGENTS.md](AGENTS.md#commands). Set up the database before running the server.

Settings come from environment variables prefixed `AI_INTERVIEWER_`; see `app/core/settings.py`.

## Session states

`created` -> `in_progress` -> `awaiting_feedback` -> `complete`. Sessions never time out: a student can leave and come back. `complete` is final. Any request that does not fit the current state returns **409** and changes nothing. The rules live in `app/interview/state.py`.

## Endpoints

| Method and path | Purpose |
| --- | --- |
| `POST /sessions` | Start an interview (`student_id`). Returns the session ID and first question. If the student has an unfinished interview, returns that one instead (`200`, `resumed: true`) with the question they were on. |
| `GET /sessions/{id}` | Current state and progress. |
| `POST /sessions/{id}/answers` | Submit a text answer. Returns the next question or follow-up, or `end`. |
| `POST /sessions/{id}/end` | Finish early. Moves to `awaiting_feedback`. |
| `GET /sessions/{id}/feedback` | Feedback. Moves `awaiting_feedback` to `complete`. 409 if the interview has not ended. |

Errors: 404 unknown session, 409 action not allowed in the current state, 422 invalid request.

## Replace a stub

Each plug-in point has a fixed signature. Replace the body and the API keeps working.

| Plug-in | File | Owner |
| --- | --- | --- |
| `pick_question(session, bank, settings)` | `app/interview/questions.py` | Question bank |
| `analyze_answer(answer, turn)` | `app/interview/rules.py` | Answer analysis |
| `next_move(session, analysis, bank, settings)` | `app/interview/rules.py` | Follow-up rules and turn caps |
| `score(session)` | `app/feedback/scoring.py` | Rubric scoring |
| `LLMProvider` (replaces `StubLLM`) | `app/providers/llm.py` | LLM and cost-per-session logging |

## PII redaction

`redact(text)` in `app/privacy/redaction.py` uses Presidio with spaCy's `en_core_web_lg` model plus custom rules in `app/privacy/detection.py`. Each detected span is replaced with a label such as `<PERSON>`, `<EMAIL>` or `<SCHOOL>`. It runs locally and makes no network calls.

- **Fails closed.** If detection errors, the result is marked `uncertain` and holds none of the original text.
- **Tech terms** that the model mistakes for names (`Docker`, `asyncio`) are kept through `content/redaction_allow_list.txt`. Terms that are also common names (Julia, Ruby, Swift) are left off on purpose, so they get redacted.
- **Tests** run on 180 fake resumes with answer keys in `tests/privacy/fixtures/` plus fake interview answers. Every PII item must be caught. Any change to `app/privacy/` must keep them all passing and add a case for the change.
- The first call loads the model, which takes a few seconds. After that, a resume takes about 20 to 30 ms.

## Cost per session

Every LLM call is priced from `content/llm_prices.json` (USD per million tokens; GPT-6 Luna is $0.10 in, $0.50 out as of 2026-11-30) and logged against the session ID with its token counts. Text is never logged.

- After each LLM call, call `service.record_llm_call(session, result, purpose)` inside the service step that made it, so the cost is saved with the session.
- A model with no entry in the price table raises `UnknownModel` instead of logging a cost of zero.
- `GET /sessions/{id}` returns `llm_calls` and `cost_usd` so far, and the total is logged when a session completes.

## Rules built in

- `redact()` runs on every answer before anything else sees it. The LLM provider accepts only `RedactedText` with status `ok`.
- Feedback quotes that are not word for word in the transcript are removed before storing.
- Logs contain session IDs and state changes only. The session view does not echo the student ID.
- Caps are enforced by settings validation: at most 12 answers per session and 2 follow-ups per question (default 1).
- Only `app/storage/` touches the database. It has three tables: `sessions` (one row per interview, feedback as JSON), `turns` (one row per question and its redacted answer, keyed by session and turn number, indexed by `question_id`) and `llm_calls` (one row per LLM call with tokens and cost). Times are stored in UTC.

## Not built yet

LLM calls, real follow-up rules and rubric scoring, voice, authentication through HireWheel, and the one-interview-per-day limit.
