# Interview practice frontend

## Run locally

1. In `backend/`, copy `.env.example` to `.env` and add a fake local access code to `ACCESS_CODES`.
2. Start the backend using the commands in `backend/AGENTS.md`. The first startup may download/load the local PII detection model.
3. In `frontend/`, copy `.env.example` to `.env` and set `VITE_API_URL` to the backend URL.
4. Run `npm ci` once, then `npm run dev` and open the Vite URL shown in the terminal.
5. Enter the same access code configured in the backend. Answer each question and submit it; feedback appears when the interview ends.

The browser sends requests only to the backend. Answers and feedback remain in page memory and are not stored in browser storage. The backend stores redacted answer text. Use fake practice answers during local development.

## Commands

- Install: `npm ci`
- Run: `npm run dev`
- Build: `npm run build`
- Lint: `npm run lint`
- Format check: `npm run format:check`
