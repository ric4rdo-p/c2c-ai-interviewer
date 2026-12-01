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
| LLM | GPT-6 Luna |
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

Setup instructions will be added once the frontend and backend are scaffolded. You'll need:

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node.js 22 and npm

Copy `backend/.env.example` to `backend/.env` and `frontend/.env.example` to `frontend/.env`, then fill in the values.

## Contributing

- Branch from `main` as `<type>/<short-description>`, for example `feat/pii-redaction`.
- Write commit messages as [Conventional Commits](https://www.conventionalcommits.org/), for example `feat(backend): add follow-up cap`.
- Open a PR to `main`. CI must pass before merging.

AI coding agents follow the rules in [`AGENTS.md`](AGENTS.md) and the `AGENTS.md` in each folder. Those files are also a good summary of the project's conventions for human contributors.
