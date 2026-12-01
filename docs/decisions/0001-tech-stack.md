# 0001: Tech stack (FastAPI, React + Vite, SQLite)

- **Status:** Accepted
- **Date recorded:** 2026-11-30

## Context

The tool needs a backend for the interview engine, PII redaction, speech-to-text, and storage, and a browser frontend for mic capture and the interview UI. Constraints:

- The PII redaction (Presidio, spaCy) and speech-to-text (faster-whisper) libraries are Python.
- Audio has to stream from the browser to the backend.
- LLM output must be structured and validated.
- C2C will maintain the tool with very little engineering time after handoff.
- For now, the MVP runs only on developers' machines. It will be hosted later.

## Decision

- **Backend: Python with FastAPI.** Python is required by the PII and speech-to-text libraries. FastAPI supports WebSockets for audio streaming, uses Pydantic to validate requests and LLM output, and generates OpenAPI docs, which helps C2C integrate the export API with HireWheel.
- **Frontend: React, TypeScript, and Vite.** The backend is separate, so server-side rendering isn't needed. Vite builds static files that can be hosted almost anywhere.
- **Storage: SQLite through SQLAlchemy, with Alembic migrations.** SQLite needs no server or setup on each developer's machine. SQLAlchemy keeps the code database-agnostic and uses parameterized queries. Alembic keeps every developer's schema in sync.

## Alternatives considered

- **Next.js:** rejected. Its server-side rendering and API routes duplicate the separate Python backend, and it adds complexity C2C would have to maintain.
- **Flask or Django:** rejected. Flask lacks built-in validation and async support for audio streaming. Django is heavier than needed.
- **Postgres from the start:** deferred. Every developer would have to install and run a database server, with no benefit while the MVP is local and the data is small. Switching later is mostly a change to the database URL.

## Consequences

- Avoid SQLite-only features so the move to Postgres stays simple.
- Make every schema change through an Alembic migration.
- Keep frontend types in sync with the backend's Pydantic schemas.
