"""Demo login: access code + user ID + password, then a login token held in a cookie.

C2C staff create accounts with scripts/create_user.py; there is no sign-up over the API.
HireWheel is the long-term login. To swap it in, replace this module: the rest of the app
only ever sees the opaque student ID from auth.student_id_for.
"""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from app.core.access import student_for_code
from app.core.auth import (
    DUMMY_HASH,
    hash_password,
    new_token,
    sha256_hex,
    verify_password,
)
from app.core.settings import Settings
from app.storage.records import LoginToken, User
from app.storage.users import UserRepository

log = logging.getLogger("ai_interviewer")

MAX_FAILED_LOGINS = 5
LOCKOUT = timedelta(minutes=15)


class LoginFailed(Exception):
    """Wrong access code, unknown user, wrong password or locked account. Deliberately one
    error, so the response never says which part was wrong."""


class NotLoggedIn(Exception):
    pass


class UnknownUser(Exception):
    pass


class LoginService:
    def __init__(self, users: UserRepository, settings: Settings, clock: Callable[[], datetime]):
        self._users = users
        self._settings = settings
        self._now = clock

    def create_user(self, password: str) -> str:
        """Create an account with the next generated ID and return that ID."""
        password_hash = hash_password(password)
        user_id = self._users.next_user_id()
        self._users.create(
            User(user_id=user_id, password_hash=password_hash, created_at=self._now())
        )
        return user_id

    def reset_password(self, user_id: str, password: str) -> None:
        """Set a new password, clear any lockout and end the user's logins."""
        if self._users.get(user_id) is None:
            raise UnknownUser(f"no user {user_id}")
        self._users.set_password(user_id, hash_password(password))

    def log_in(self, access_code: str, user_id: str, password: str) -> str:
        """Check all three and return a new login token. Raises LoginFailed otherwise."""
        user = self._users.get(user_id)
        # Always run the password check, so timing doesn't reveal which IDs exist.
        password_ok = verify_password(password, user.password_hash if user else DUMMY_HASH)
        code_ok = student_for_code(access_code, self._settings.access_codes) is not None
        now = self._now()
        if user is None:
            log.info("login failed")
            raise LoginFailed
        if user.locked_until is not None and user.locked_until > now:
            log.info("login refused: account locked")
            raise LoginFailed
        if not (password_ok and code_ok):
            self._record_failure(user, now)
            raise LoginFailed
        self._users.set_login_state(user.user_id, 0, None)
        token = new_token()
        self._users.add_token(
            LoginToken(
                token_hash=sha256_hex(token),
                user_id=user.user_id,
                code_hash=sha256_hex(access_code),
                created_at=now,
                expires_at=now + timedelta(hours=self._settings.login_ttl_hours),
            )
        )
        log.info("login ok")
        return token

    def user_for_token(self, token: str) -> str:
        """The user ID a login token belongs to. Raises NotLoggedIn if the token is unknown,
        expired, or was opened with an access code that is no longer configured."""
        if not token:
            raise NotLoggedIn
        login = self._users.get_token(sha256_hex(token))
        if login is None or login.expires_at <= self._now():
            raise NotLoggedIn
        if login.code_hash not in {sha256_hex(c) for c in self._settings.access_codes}:
            raise NotLoggedIn
        return login.user_id

    def log_out(self, token: str) -> None:
        if token:
            self._users.delete_token(sha256_hex(token))
            log.info("logout")

    def _record_failure(self, user: User, now: datetime) -> None:
        failures = user.failed_logins + 1
        if failures >= MAX_FAILED_LOGINS:
            self._users.set_login_state(user.user_id, 0, now + LOCKOUT)
            log.info("login failed: account locked")
        else:
            self._users.set_login_state(user.user_id, failures, None)
            log.info("login failed")
