# AGENTS.md

Instructions for AI coding agents working in this repo. Each folder has its own rules in `frontend/AGENTS.md`, `backend/AGENTS.md`, and `docs/AGENTS.md`. Read the one for the folder you're working in.

## Project

This is a browser-based, voice-driven mock interview tool for Code2College (C2C), a nonprofit that serves high school students. The tool asks interview questions and adaptive follow-ups, then gives rubric-scored feedback that quotes the student's own answers. It is for practice, not assessment. Texas Luminescence is building it and will hand it off to C2C, who will maintain it with very little engineering time. Choose simple, readable code over clever code.

Users are minors. The privacy rules below are non-negotiable.

## Current stage: local MVP

- Everything runs on a developer's machine. Don't add cloud hosting, Docker, deploy scripts, or infrastructure unless asked.
- Keep the code portable so it can be hosted later. All config (URLs, ports, keys, database path) comes from environment variables. No hardcoded `localhost`, absolute paths, or machine-specific settings.

## Repo layout

```
frontend/   React + TypeScript + Vite browser app
backend/    Python FastAPI service: interview engine, feedback, PII redaction, storage
docs/       Architecture, decisions, data contract, runbook
.github/    CI workflows
```

## Stack

| Area | Choice |
| --- | --- |
| Frontend | React, TypeScript (strict), Vite, Vitest, react-markdown |
| Backend | Python 3.12, FastAPI, Pydantic, uv, pytest, Ruff |
| Storage | SQLite via SQLAlchemy + Alembic |
| LLM | GPT-6 Luna |
| Speech-to-text | faster-whisper (tiny), runs in the backend |
| Text-to-speech | Google TTS |
| PII redaction | Presidio + spaCy + custom rules |

The tools in this table, and their usual companion packages, are pre-approved. Ask before adding any other dependency, service, or paid API. Prefer free, open-source options.

## Commands

None are set up yet. When you add tooling (run, test, lint, format), put the exact commands in that folder's `AGENTS.md` in the same change.

## Non-negotiable rules

### Privacy

1. No PII may reach any AI or third-party service (LLM, TTS, or any external API). All text sent to the LLM goes through the backend's redaction module first, with no exceptions. That includes resume text, transcripts, and test or debug calls.
2. Audio is processed in memory only. Never write audio to disk, temp files, logs, the database, or browser storage. Never handle video.
3. Store only redacted transcripts, feedback, and session metadata.
4. Never log transcripts, resume text, audio, access codes, or PII. Log IDs and event names instead.
5. Use fake data only. Never put real student data in the repo.

### Correctness guarantees

- Every quote in feedback must appear word-for-word in the transcript. The quote check runs before feedback is returned or stored.
- Interview limits are enforced in code, not only in prompts: 2 follow-ups per question, 12 interviewer turns, 1 interview per student per day.

### Security

- Secrets live in git-ignored `.env` files. Keep `.env.example` current, listing every variable with no real values. Never commit, print, or log a secret.
- API keys stay in the backend. The frontend never calls the LLM, TTS, or any other service that needs a key.
- Validate all input at the API boundary (types, lengths, sizes). If input is invalid, reject it rather than guessing.
- Treat student answers and resume text as untrusted input to the LLM. In prompts, keep them clearly separate from instructions. Validate LLM output against a schema before using it. Never execute or eval model output.
- Never use `eval`, shell commands, or raw SQL built from user input.
- Commit lockfiles and pin dependency versions.

## Code quality

- Follow the layering in each folder's `AGENTS.md`. Dependencies point one way only.
- Keep functions and modules small and single-purpose. Use descriptive names. Type everything.
- No dead code, commented-out code, or leftover debug prints. Every TODO needs a reason.
- Don't build abstractions for needs that might come later. Wait until code is duplicated before extracting it.
- Content (question bank, rubric, expected elements, prompts) lives in data files under `backend/content/`, never inline in code. Prompts can be edited freely. Don't change the question bank, rubric, or expected elements without asking. Zachary (C2C) approves those.
- New behavior needs unit tests.

## Scope

- Stay on the task you were given. Don't make project-wide changes: no repo-wide refactors, renames, reformatting, dependency upgrades, or config changes unless asked.
- If you spot a problem outside your task, mention it in your summary instead of fixing it.
- Ask before changing any of these: the data contract or export API schema, dependencies not in the stack table, CI, `.env.example`, or the question bank, rubric, or expected elements.

## Git and PRs

- `main` is protected. Never commit or push to it directly.
- Branch names: `<type>/<short-description>`, e.g. `feat/pii-redaction`, `fix/quote-check-punctuation`.
- Commit messages follow Conventional Commits: `<type>(<scope>): <summary>`.
  - Types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `ci`
  - Scopes: `frontend`, `backend`, `docs`, `ci`
  - Example: `feat(backend): add follow-up cap to interview engine`
- The PR description covers what changed and why, how it was tested, and `Touches PII/audio handling: yes/no`. Add screenshots for UI changes.
- Squash-merge only after CI passes.
- Don't push or open PRs unless the user asks.

## CI

`.github/workflows/ci.yml` runs on every push. It scans for secrets (gitleaks, full history), lints, checks formatting, and runs unit tests. The backend and frontend jobs skip their steps until those folders are set up, and tests skip until test files exist. Each folder's `AGENTS.md` lists what CI expects there. All checks must pass before a merge. Never disable, skip, or loosen a check to get a build passing. Fix the cause instead.
