"""The only code that touches the database."""

import threading

from sqlalchemy import create_engine
from sqlalchemy.orm import Session as DbSession
from sqlalchemy.pool import StaticPool

from app.storage.records import Session
from app.storage.tables import Base, SessionRow


class SessionRepository:
    def __init__(self, database_url: str):
        # An in-memory SQLite database exists per connection, so all threads must share one.
        in_memory = database_url == "sqlite://"
        options = (
            {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
            if in_memory
            else {}
        )
        self._engine = create_engine(database_url, **options)
        self._lock = threading.Lock()

    def create_schema(self) -> None:
        """For throwaway databases (tests, demo). Real databases are set up by Alembic."""
        Base.metadata.create_all(self._engine)

    def create(self, session: Session) -> None:
        with self._lock, DbSession(self._engine) as db, db.begin():
            db.add(_to_row(session))

    def get(self, session_id: str) -> Session | None:
        with self._lock, DbSession(self._engine) as db:
            row = db.get(SessionRow, session_id)
            return Session.model_validate_json(row.data) if row else None

    def save(self, session: Session) -> None:
        with self._lock, DbSession(self._engine) as db, db.begin():
            db.merge(_to_row(session))

    def close(self) -> None:
        self._engine.dispose()


def _to_row(session: Session) -> SessionRow:
    return SessionRow(
        session_id=session.session_id,
        student_id=session.student_id,
        track=session.track,
        state=session.state.value,
        started_at=session.started_at,
        updated_at=session.updated_at,
        data=session.model_dump_json(),
    )
