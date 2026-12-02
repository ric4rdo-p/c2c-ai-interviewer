# 0006: Demo login (access code + user ID + password)

- **Status:** Accepted, for the demo only
- **Date recorded:** 2026-12-01

## Context

The pilot let students in with an access code alone. For the demo, C2C wants each student to have their own account, created by C2C staff, and to see the resume redaction step before the interview. HireWheel is still the long-term login, so this must be easy to remove.

## Decision

Students log in with three things, and all three must be right:

- an **access code** from `ACCESS_CODES` (the pilot or cohort gate, as before),
- a **user ID** that staff created, such as `c2c-0001`,
- a **password** that staff set.

How it works:

- **Accounts:** staff run `uv run python -m scripts.create_user`. There is no sign-up page, because the users are minors. User IDs are generated, never names or emails.
- **Passwords:** hashed with `scrypt` from Python's standard library, with a random salt per password, so no new dependency was needed. Five wrong tries lock an account for 15 minutes.
- **The login token:** a random token in an HttpOnly, `SameSite=Strict` cookie. Only its hash is stored. Every POST must come from `FRONTEND_ORIGIN`. A login lasts `LOGIN_TTL_HOURS` (8 by default).
- **Access codes still matter after login:** each login records a hash of the code it used, and removing that code from `ACCESS_CODES` ends the login.
- **The seam for HireWheel:** interview code only sees an opaque student ID (a hash of the user ID). Swapping in HireWheel replaces `app/core/login.py` and the login form, and nothing else.

## Alternatives considered

- **Access code alone:** simple, but one code per student is hard to hand out and can't be changed by the student's own password.
- **`argon2-cffi` for hashing:** the stronger standard choice, but it's a new dependency. `scrypt` is built in and strong enough for a demo.
- **Token in browser memory:** avoids cookies, but every page refresh logs the student out.

## Consequences

- The local database has two new tables, `users` and `login_tokens` (migration 0004). Both hold hashes only.
- Sessions are now filed under the account, so any old local test sessions filed under an access code no longer appear.
- Frontend and backend must be on the same site (for local work, use `localhost` for both, not `127.0.0.1` for one), or the browser won't send the `SameSite=Strict` cookie.
- Set `COOKIE_SECURE=true` once the app is served over HTTPS.
