# AI Interviewer: backend skeleton

A runnable skeleton of the AI Interviewer backend. Every endpoint exists and returns **placeholder** answers, and session state is tracked for real. The real logic (PII redaction, LLM analysis, follow-up rules, rubric scoring) plugs in later through fixed stub functions. This is the "API skeleton and session state" task.

> Status: DRAFT. The question bank in `content/questions.json` is a placeholder. Use fake data only: redaction is still a stub.

## Run it

The commands are in [AGENTS.md](AGENTS.md#commands). Set up the database before running the server.

Settings come from environment variables prefixed `AI_INTERVIEWER_`; see `app/core/settings.py`.

## Session states

`created` -> `in_progress` -> `awaiting_feedback` -> `complete`. An in-progress session with no activity for 30 minutes becomes `expired`. `complete` and `expired` are final. Any request that does not fit the current state returns **409** and changes nothing. The rules live in `app/interview/state.py`.

## Endpoints

| Method and path | Purpose |
| --- | --- |
| `POST /sessions` | Start an interview (`student_id`, `track`). Returns the session ID and first question. |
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
| `redact(text)` | `app/privacy/redaction.py` | PII redaction service |
| `LLMProvider` (replaces `StubLLM`) | `app/providers/llm.py` | LLM and cost-per-session logging |

## Rules built in

- `redact()` runs on every answer before anything else sees it. The LLM provider accepts only `RedactedText` with status `ok`, so nothing can be sent while redaction is a stub.
- Feedback quotes that are not word for word in the transcript are removed before storing.
- Logs contain session IDs and state changes only. The session view does not echo the student ID.
- Caps are enforced by settings validation: at most 12 answers per session and 2 follow-ups per question (default 1).
- Only `app/storage/` touches the database.

## Not built yet

Real PII redaction, LLM calls, real follow-up rules and rubric scoring, voice, authentication through HireWheel, and the one-interview-per-day limit.
