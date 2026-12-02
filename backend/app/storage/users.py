"""Demo login accounts and login tokens. Only hashes are stored, never a password or token."""

import re
import threading
from datetime import datetime

from sqlalchemy import Engine, delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.storage.records import LoginToken, User
from app.storage.tables import LoginTokenRow, UserRow

USER_ID_PREFIX = "c2c-"
USER_ID_NUMBER = re.compile(rf"{USER_ID_PREFIX}(\d+)")


class UserExists(Exception):
    pass


class UserRepository:
    def __init__(self, engine: Engine, lock: threading.Lock):
        self._engine = engine
        self._lock = lock

    def next_user_id(self) -> str:
        """The next free generated ID: c2c-0001, c2c-0002..."""
        with self._lock, DbSession(self._engine) as db:
            ids = db.scalars(select(UserRow.user_id))
            numbers = [int(m.group(1)) for i in ids if (m := USER_ID_NUMBER.fullmatch(i))]
        return f"{USER_ID_PREFIX}{max(numbers, default=0) + 1:04d}"

    def create(self, user: User) -> None:
        try:
            with self._lock, DbSession(self._engine) as db, db.begin():
                db.add(UserRow(**user.model_dump()))
        except IntegrityError as error:
            raise UserExists(f"user {user.user_id} already exists") from error

    def get(self, user_id: str) -> User | None:
        with self._lock, DbSession(self._engine) as db:
            row = db.get(UserRow, user_id)
            return _to_user(row) if row else None

    def set_login_state(
        self, user_id: str, failed_logins: int, locked_until: datetime | None
    ) -> None:
        with self._lock, DbSession(self._engine) as db, db.begin():
            db.execute(
                update(UserRow)
                .where(UserRow.user_id == user_id)
                .values(failed_logins=failed_logins, locked_until=locked_until)
            )

    def set_password(self, user_id: str, password_hash: str) -> None:
        """New password: clears any lockout and ends every login the user had."""
        with self._lock, DbSession(self._engine) as db, db.begin():
            db.execute(
                update(UserRow)
                .where(UserRow.user_id == user_id)
                .values(password_hash=password_hash, failed_logins=0, locked_until=None)
            )
            db.execute(delete(LoginTokenRow).where(LoginTokenRow.user_id == user_id))

    def add_token(self, token: LoginToken) -> None:
        with self._lock, DbSession(self._engine) as db, db.begin():
            db.add(LoginTokenRow(**token.model_dump()))

    def get_token(self, token_hash: str) -> LoginToken | None:
        with self._lock, DbSession(self._engine) as db:
            row = db.get(LoginTokenRow, token_hash)
            if row is None:
                return None
            return LoginToken(
                token_hash=row.token_hash,
                user_id=row.user_id,
                code_hash=row.code_hash,
                created_at=row.created_at,
                expires_at=row.expires_at,
            )

    def delete_token(self, token_hash: str) -> None:
        with self._lock, DbSession(self._engine) as db, db.begin():
            db.execute(delete(LoginTokenRow).where(LoginTokenRow.token_hash == token_hash))


def _to_user(row: UserRow) -> User:
    return User(
        user_id=row.user_id,
        password_hash=row.password_hash,
        created_at=row.created_at,
        failed_logins=row.failed_logins,
        locked_until=row.locked_until,
    )
