# Frontend: agent rules

Read the root `AGENTS.md` first. This file adds rules specific to the frontend.

## Structure

This is the recommended layout and may change as the code grows. If the code and this tree disagree, follow the code and update the tree.

```
frontend/src/
  app/          App shell, routing, providers
  features/     One folder per flow: setup/, interview/, feedback/
                Each has its own components/, hooks/, and api.ts
  components/   Shared, presentational UI only
  lib/          API client, audio capture, utilities
  types/        Shared types
```

- Features don't import from each other. Code that more than one feature needs moves to `components/` or `lib/`.
- Components mostly render. Non-trivial logic (data fetching, audio, multi-step state) goes in hooks. Simple UI state like a toggle can stay in the component.
- Split a component when it does more than one thing.

## API

- All requests go through the single API client in `lib/`. Never call `fetch` from a component.
- The backend URL comes from `VITE_API_URL`. Don't hardcode hosts.
- Request and response types must match the backend's Pydantic schemas. Don't invent fields.

## Privacy and security

- The browser talks only to our backend. Don't call the LLM, TTS, or analytics from the frontend.
- Never put API keys in frontend code or in `VITE_` variables. Everything in those is public.
- Never put audio, transcripts, resume text, feedback, or access codes in localStorage, sessionStorage, IndexedDB, or cookies. Keep them in memory.
- The one exception: a non-sensitive session ID may go in sessionStorage so a page refresh can resume the interview.
- The login cookie is the other exception. The backend sets it as HttpOnly and `SameSite=Strict`. The frontend never reads, writes or stores it; it only sends requests with `credentials: "include"`. The access code and password stay in the login form's memory and are cleared once login succeeds.
- Stream microphone audio to the backend. Don't record it into files or blobs that outlive the request.
- Release the microphone when the interview ends or the component unmounts.
- Render user text as plain text. Model output may be rendered as Markdown with `react-markdown`, with raw HTML turned off. Never use `dangerouslySetInnerHTML`.

## Style

- TypeScript in strict mode. No `any`, and no `@ts-ignore` without a comment explaining why.
- ESLint and Prettier.
- Function components and hooks only.
- Students may have low-end hardware, so keep the bundle small. Ask before adding UI or state-management libraries.
- Make it accessible: labeled controls, full keyboard use, and a visible speaking/listening state.

## Tests

Tests use Vitest and React Testing Library. Mock the API client. Test what the user sees and does, not implementation details.

## Commands

- Install: `npm ci`
- Run: `npm run dev`
- Build: `npm run build`
- Landing page motion tests (Node 22.6+): `node --experimental-strip-types --test tests/storyMotion.test.mjs`
- Lint: `npm run lint`
- Format: `npm run format`
- Format check: `npm run format:check`

## What CI expects

CI starts running frontend checks once `frontend/package.json` exists. It runs:

- `npm ci`, so `package-lock.json` must be committed
- `npm run lint` (ESLint)
- `npm run format:check` (`prettier --check .`)
- `npm test`, once any `src/**/*.test.ts` or `src/**/*.test.tsx` file exists. The `test` script must be `vitest run` so it doesn't stay in watch mode.

Define these scripts in `package.json` when you set up the frontend.
