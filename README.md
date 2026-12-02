# Code2College AI Mock Interviewer

A browser-based, voice-driven mock interview tool for Code2College (C2C) students, built by Texas Luminescence at UT Austin.

Students can practice an internship interview on their own, with no staff present. The tool asks questions, asks follow-ups based on what the student says, and ends with rubric-scored feedback that quotes the student's own answers. It is for practice only. Scores never feed placement decisions.

## Status

Early development. The current goal is a text-only prototype of the full interview loop, running locally. Voice, the full student UI, and hosting come later.

## How it works

1. **Setup:** mic check and a short tutorial.
2. **Interview:** behavioral questions, plus an optional technical track (Beginner or Advanced) where the student solves a short coding problem out loud. The interviewer asks follow-ups when part of an answer is missing.
3. **Feedback:** scores for each rubric category, an overall result, and specific "Glow" and "Grow" points tied to moments in the interview.

Every quote in the feedback is checked against the transcript automatically, so the tool never claims a student said something they didn't.

## Privacy

Users are high school students, so privacy is built into the design:

- **No PII goes to AI services.** Resumes and transcripts pass through local PII redaction (Presidio + spaCy + custom rules) before reaching the LLM.
- **Audio stays in memory.** Speech-to-text runs locally. Audio is never saved, and video is never recorded.
- **Minimal storage.** Only redacted transcripts and feedback are kept.

## Tech stack

| Area | Choice |
| --- | --- |
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| Storage | SQLite (SQLAlchemy + Alembic) |
| LLM | Hosted Gemini and Hugging Face for answer-evaluation and follow-up testing |
| Speech-to-text | faster-whisper (tiny) |
| Text-to-speech | Google TTS |
| PII redaction | Presidio + spaCy + custom rules |

The reasoning behind each choice is in [`docs/decisions/`](docs/decisions/).

## Repo layout

```
frontend/          Browser app
backend/           API, interview engine, feedback, PII redaction, storage
backend/content/   Question bank, expected elements, rubric
docs/              Architecture, decisions, data contract
```

## Getting started

Everything runs locally. You need two terminals: one for the backend, one for the frontend. Commands below are for PowerShell on Windows; they work the same in a macOS or Linux shell.

### 1. Install the tools

- Python 3.12 and [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 for you if it's missing.
- Node.js 22 and npm.

### 2. Set up the backend

From the repo root:

```powershell
cd backend
Copy-Item .env.example .env
```

Open `backend/.env` and set:

- `ACCESS_CODES`: one or more fake codes, comma-separated, e.g. `ACCESS_CODES=demo-code-1`. Students need one of these to log in.
- Leave the rest as they are. `OPENAI_API_KEY` and `GOOGLE_APPLICATION_CREDENTIALS` aren't used yet: the LLM is still a stub.

Then install, set up the database and create a login account:

```powershell
uv sync --locked                                # install dependencies (the first run downloads the spaCy model)
uv run alembic upgrade head                     # create or update backend/data/interviewer.db
uv run python -m scripts.create_user            # prints a new user ID such as c2c-0001
```

`create_user` asks you to choose a password (at least 10 characters) and type it twice. Nothing shows while you type. Only a hash is saved, so write the password down. To change it later: `uv run python -m scripts.create_user --reset-password c2c-0001`. Run this in your own terminal: the password prompt needs a keyboard.

Start the server:

```powershell
uv run uvicorn app.main:create_app --factory --reload
```

It runs at `http://localhost:8000`. The first request that redacts text takes a few seconds while the PII model loads.

### 3. Set up the frontend

In a second terminal, from the repo root:

```powershell
cd frontend
Copy-Item .env.example .env    # VITE_API_URL=http://localhost:8000 is already right
npm ci
npm run dev
```

### 4. Open the app

Go to **`http://localhost:5173`**. Use exactly this address, not `127.0.0.1` or the "Network" address Vite also prints: the backend only accepts requests from `FRONTEND_ORIGIN` (`http://localhost:5173`), and the browser only sends the login cookie when both use `localhost`.

Log in with:

- **Access code:** one from `ACCESS_CODES` in `backend/.env`
- **User ID:** the one `create_user` printed, e.g. `c2c-0001`
- **Password:** the one you chose

Then you can upload a PDF resume to see what the AI sees after redaction (fake resumes are in `backend/tests/privacy/fixtures/pdf/`), take the interview, and read the feedback. Use fake data only.

### After pulling new changes

```powershell
cd backend; uv sync --locked; uv run alembic upgrade head
cd ../frontend; npm ci
```

Stop `npm run dev` before `npm ci`, or Windows may refuse to replace a file it has open (an `EPERM` error).

### Run the checks

| | Backend (`backend/`) | Frontend (`frontend/`) |
| --- | --- | --- |
| Tests | `uv run pytest` | none yet |
| Lint | `uv run ruff check .` | `npm run lint` |
| Format check | `uv run ruff format --check .` | `npm run format:check` |
| Build | | `npm run build` |

On Windows, `npm run format:check` can flag files only because git checked them out with Windows line endings. `npx prettier --check --end-of-line auto .` ignores that; CI runs on Linux and isn't affected.

### Troubleshooting

- **"Can't reach the interview server":** the backend isn't running, or the page isn't open at exactly `http://localhost:5173`. If Vite started on another port, set `FRONTEND_ORIGIN` in `backend/.env` to match and restart the backend.
- **"Access code, user ID or password is wrong":** check all three. Five wrong tries lock the account for 15 minutes; `create_user --reset-password` unlocks it.
- **"Not logged in" after a while:** a login lasts 8 hours (`LOGIN_TTL_HOURS`). Log in again; an unfinished interview picks up where it left off.
- **Start with an empty database:** stop the backend, delete `backend/data/interviewer.db`, then run `uv run alembic upgrade head` and `create_user` again.

More detail: `backend/README.md` (API, login, redaction) and the `AGENTS.md` in each folder (commands and rules).

### Test answer evaluation and follow-ups

Use Python 3.12. Set `GEMINI_API_KEY` or `HF_TOKEN` in the shell environment before starting the demo.

Run these commands from the repository root.

```sh
python -m pip install -r backend/requirements-demo.txt
python -m streamlit run backend/answer_evaluation_demo.py --server.address 127.0.0.1
```

The demo locally redacts your inputs and shows the evaluation, follow-up decision,
and API trace. Use fictional answers for testing.

After an HTTP 429, each evaluation or follow-up tries the next configured model in order.

| Order | Model | Environment variable |
| --- | --- | --- |
| 1 | Gemini 3.1 Flash-Lite (override with `GEMINI_MODEL`) | `GEMINI_API_KEY` |
| 2 | Hugging Face Qwen3-32B (override with `HF_MODEL`) | `HF_TOKEN` with Inference Providers permission |

Set optional keys before starting Streamlit. The app skips providers whose key is missing.
For zero-cost testing, use a Gemini free-tier project and a Hugging Face account with
available included credits and paid usage disabled. [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)
and [Hugging Face credits](https://huggingface.co/docs/inference-providers/pricing).

#### Run the evaluator directly

Use the same dependencies and environment variables as the demo.

From `backend/`, run this Python example with synthetic data. The direct evaluator
expects its caller to redact the text before passing it in.

```python
from answer_evaluation import (
    create_hosted_client,
    evaluate_answer,
    generate_follow_up_question,
    select_follow_up,
)
from app.privacy.redaction import redact

safe_question = redact("Tell me about a time you solved a problem on a team.", kind="answer")
safe_answer = redact("Our robot stopped moving during practice. We fixed it together.", kind="answer")
if safe_question.status != "ok" or safe_answer.status != "ok":
    raise RuntimeError("Local redaction failed.")
question, answer = safe_question.text, safe_answer.text

with create_hosted_client() as client:
    evaluation = evaluate_answer(question, answer, "behavioral", client=client)
    decision = select_follow_up(evaluation, follow_ups_asked=0, interviewer_turns=1)
    follow_up = generate_follow_up_question(decision, question, answer, client=client)
    print(evaluation.model_dump())
    print(decision.action, follow_up)
```

## Contributing

- Branch from `main` as `<type>/<short-description>`, for example `feat/pii-redaction`.
- Write commit messages as [Conventional Commits](https://www.conventionalcommits.org/), for example `feat(backend): add follow-up cap`.
- Open a PR to `main`. CI must pass before merging.

AI coding agents follow the rules in [`AGENTS.md`](AGENTS.md) and the `AGENTS.md` in each folder. Those files are also a good summary of the project's conventions for human contributors.
