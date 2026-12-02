# Interview practice frontend

## Run locally

Full setup, including the backend and creating a login, is in the [root README](../README.md#getting-started). In short: start the backend, then run `npm ci` once and `npm run dev`, and open exactly `http://localhost:5173` (not `127.0.0.1` or the Network address). Log in with an access code, user ID and password.

The browser sends requests only to the backend. Answers and feedback remain in page memory and are not stored in browser storage. The backend stores redacted answer text. Use fake practice answers during local development.

## Commands

- Install: `npm ci`
- Run: `npm run dev`
- Build: `npm run build`
- Lint: `npm run lint`
- Format check: `npm run format:check`
