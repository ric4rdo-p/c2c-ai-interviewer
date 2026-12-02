"""Create a demo login account, or reset its password. For C2C staff; there is no sign-up.

uv run python -m scripts.create_user                            # new account, ID is generated
uv run python -m scripts.create_user --reset-password c2c-0001  # new password, ends its logins

The password is typed twice and never shown, stored or logged; only its hash is saved. Students
also need an access code from ACCESS_CODES to log in. Uses DATABASE_URL from backend/.env, so
run `uv run alembic upgrade head` first.
"""

import argparse
import getpass
from datetime import UTC, datetime

from app.core.auth import WeakPassword
from app.core.login import LoginService, UnknownUser
from app.core.settings import Settings
from app.storage.repository import SessionRepository
from app.storage.users import UserRepository


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset-password", metavar="USER_ID", help="set a new password")
    args = parser.parse_args()

    settings = Settings()
    sessions = SessionRepository(settings.database_url)
    users = UserRepository(sessions.engine, sessions.lock)
    logins = LoginService(users, settings, lambda: datetime.now(UTC))
    try:
        password = _ask_password()
        if args.reset_password:
            logins.reset_password(args.reset_password, password)
            print(f"Password reset for {args.reset_password}. Their old logins have ended.")
        else:
            print(f"Created user {logins.create_user(password)}.")
    except (WeakPassword, UnknownUser) as error:
        print(f"Not done: {error}.")
        return 1
    finally:
        sessions.close()
    return 0


def _ask_password() -> str:
    password = getpass.getpass("Password: ")
    if getpass.getpass("Type it again: ") != password:
        raise WeakPassword("the two passwords don't match")
    return password


if __name__ == "__main__":
    raise SystemExit(main())
