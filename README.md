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
| LLM | Groq GPT-OSS 20B for local answer-evaluation and follow-up testing |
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

### Test answer evaluation and follow-ups with Groq

Use Python 3.12. Set `GROQ_API_KEY` in the shell environment before starting the demo.
[Get a Groq API key](https://console.groq.com/keys).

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
| 1 | Groq GPT-OSS 20B (override with `LLM_MODEL`) | `GROQ_API_KEY` |
| 2 | Groq GPT-OSS 120B | Same Groq key |
| 3 | Gemini 3.1 Flash-Lite (override with `GEMINI_MODEL`) | `GEMINI_API_KEY` |
| 4 | Hugging Face Qwen3-32B (override with `HF_MODEL`) | `HF_TOKEN` with Inference Providers permission |

Set optional keys before starting Streamlit. The app skips providers whose key is missing.
For zero-cost testing, use a Gemini free-tier project and a Hugging Face account with
available included credits and paid usage disabled. [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)
and [Hugging Face credits](https://huggingface.co/docs/inference-providers/pricing).

#### Run the evaluator directly

Use the same dependencies and set `GROQ_API_KEY` in the shell environment. The standalone
evaluator reads process environment variables. It defaults to `openai/gpt-oss-20b` on
[Groq's Free Plan](https://console.groq.com/docs/rate-limits). To try another
Groq model that supports strict structured output and low reasoning effort, set `LLM_MODEL`.

From `backend/`, run this Python example with synthetic data. The direct evaluator
expects its caller to redact the text before passing it in.

```python
from answer_evaluation import (
    create_groq_client,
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

with create_groq_client() as client:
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
