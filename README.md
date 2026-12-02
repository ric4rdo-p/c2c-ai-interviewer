# Code2College AI Mock Interviewer

A browser-based, voice-driven mock interview tool for Code2College (C2C) students, built by Texas Luminescence at UT Austin.

Students can practice an internship interview on their own, with no staff present. The tool asks questions, asks follow-ups based on what the student says, and ends with rubric-scored feedback that quotes the student's own answers. It is for practice only. Scores never feed placement decisions.

## Status

Early development. The current goal is a text-only prototype of the full interview loop, running locally. Voice, the full student UI, and hosting come later.

## How it works

1. **Setup.** Sign in and optionally upload a résumé for a personalized opener.
2. **Interview.** Answer a résumé question, a behavioral question, and a technical question. Each can have one follow-up based on your answer.
3. **Feedback.** Review strengths from individual answers, concrete next steps, and skill explanations with excerpts from your answers.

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
| LLM | OpenAI Responses API with GPT-6 Luna |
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

The shared student demo runs the React frontend and FastAPI backend from the same checkout of `main`. Start both terminals in the repository root. To update an existing checkout:

```powershell
git switch main
git pull --ff-only origin main
git rev-parse --short HEAD
```

Compare the printed commit with your teammate’s if the screens differ. The commands below use Windows PowerShell.

### 1. Install the tools

- Python 3.12 and [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 for you if it's missing.
- Node.js 22 and npm.

### 2. Set up the backend

From the repo root:

```powershell
cd backend
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Open `backend/.env` and set:

- `ACCESS_CODES`: one or more fake codes, comma-separated, e.g. `ACCESS_CODES=demo-code-1`. Students need one of these to log in.
- Set `OPENAI_API_KEY` in your backend environment or local `backend/.env`. The key must have access to `gpt-6-luna` and available API quota. Each developer supplies their own credentials.

Then install, set up the database and create a login account:

```powershell
uv sync --locked                                # install dependencies (the first run downloads the spaCy model)
uv run alembic upgrade head                     # create or update backend/data/interviewer.db
uv run python -m scripts.create_user            # prints a new user ID such as c2c-0001
```

`create_user` asks you to choose a password (at least 10 characters) and type it twice. Nothing shows while you type. Only a hash is saved, so write the password down. To change it later: `uv run python -m scripts.create_user --reset-password c2c-0001`. Run this in your own terminal: the password prompt needs a keyboard.

Start the server:

```powershell
if (!$env:OPENAI_API_KEY) {
    $env:OPENAI_API_KEY = [Environment]::GetEnvironmentVariable("OPENAI_API_KEY", "User")
}
if (!$env:OPENAI_API_KEY) {
    $env:OPENAI_API_KEY = [Environment]::GetEnvironmentVariable("OPENAI_API_KEY", "Machine")
}
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --reload
```

It runs at `http://localhost:8000`. The first request that redacts text takes a few seconds while the PII model loads.

### 3. Set up the frontend

In a second terminal, from the repo root:

```powershell
cd frontend
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# frontend/.env should point VITE_API_URL at http://localhost:8000 for this local demo.
npm.cmd ci
npm.cmd run dev -- --port 5173 --strictPort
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
cd ../frontend; npm.cmd ci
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
- **Only a feedback retry button or missing scores.** This can happen when the model could not score saved answers. Check that the backend terminal loaded a valid key with access to Luna, restart the API, and retry the saved report. Both answer endpoints use the same adaptive rules. A failed follow-up decision keeps the current question open.
- **"Not logged in" after a while:** a login lasts 8 hours (`LOGIN_TTL_HOURS`). Log in again; an unfinished interview picks up where it left off.
- **Start with an empty database:** stop the backend, delete `backend/data/interviewer.db`, then run `uv run alembic upgrade head` and `create_user` again.

More detail: `backend/README.md` (API, login, redaction) and the `AGENTS.md` in each folder (commands and rules).

### Optional developer tool for inspecting one answer

Use Python 3.12. Set `OPENAI_API_KEY` in the shell environment before starting the demo.

Run these commands from the repository root.

```sh
python -m pip install -r backend/requirements-demo.txt
python -m streamlit run backend/answer_evaluation_demo.py --server.address 127.0.0.1
```

The Streamlit console inspects one synthetic answer. For the full student interview and final report, use the React app and FastAPI instructions above. The console locally redacts your inputs and shows the evaluation, follow-up decision,
and API trace. Use fictional answers for testing.

The demo uses the OpenAI Responses API with strict structured outputs and the model `gpt-6-luna`.

#### Run the evaluator directly

Use the same dependencies and environment variables as the demo.

From `backend/`, run this Python example with synthetic data. The direct evaluator
expects its caller to redact the text before passing it in.

```python
from answer_evaluation import (
    create_luna_client,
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

with create_luna_client() as client:
    evaluation = evaluate_answer(question, answer, "behavioral", client=client)
    decision = select_follow_up(evaluation, follow_ups_asked=0, interviewer_turns=1, question_type="behavioral")
    follow_up = generate_follow_up_question(decision, question, answer, client=client)
    print(evaluation.model_dump())
    print(decision.action, follow_up)
```

## Contributing

- Branch from `main` as `<type>/<short-description>`, for example `feat/pii-redaction`.
- Write commit messages as [Conventional Commits](https://www.conventionalcommits.org/), for example `feat(backend): add follow-up cap`.
- Open a PR to `main`. CI must pass before merging.

AI coding agents follow the rules in [`AGENTS.md`](AGENTS.md) and the `AGENTS.md` in each folder. Those files are also a good summary of the project's conventions for human contributors.
