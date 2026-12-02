"""The only code that touches the database."""

import threading
from pathlib import Path

from sqlalchemy import Engine, create_engine, select, update
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession
from sqlalchemy.pool import StaticPool

from app.storage.records import Feedback, LLMCall, Session, State, Turn
from app.storage.tables import Base, LLMCallRow, SessionRow, TurnRow


class AlreadyOpen(Exception):
    """The student already has an unfinished session."""


class StaleSession(Exception):
    """Another request saved this session after it was loaded, so this save was refused."""


def make_engine(database_url: str) -> Engine:
    """Used by the app and by Alembic, so both open the same database the same way."""
    url = make_url(database_url)
    if url.get_backend_name() == "sqlite" and url.database in (None, "", ":memory:"):
        # An in-memory SQLite database exists per connection, so all threads must share one.
        return create_engine(
            database_url, poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
    if url.get_backend_name() == "sqlite":
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(database_url)


class SessionRepository:
    def __init__(self, database_url: str):
        self._engine = make_engine(database_url)
        self._lock = threading.Lock()

    @property
    def engine(self) -> Engine:
        """Shared with UserRepository, so an in-memory test database is one database."""
        return self._engine

    @property
    def lock(self) -> threading.Lock:
        """Shared with UserRepository: one lock for every use of the engine."""
        return self._lock

    def create_schema(self) -> None:
        """For throwaway databases (tests, demo). Real databases are set up by Alembic."""
        Base.metadata.create_all(self._engine)

    def create(self, session: Session) -> None:
        """Raises AlreadyOpen if the student already has a session in progress."""
        try:
            with self._lock, DbSession(self._engine) as db, db.begin():
                db.add(_session_row(session))
                db.flush()  # the session row must exist before rows that point to it
                db.add_all(_turn_rows(session) + _call_rows(session))
        except IntegrityError as error:
            raise AlreadyOpen("student already has a session in progress") from error

    def get(self, session_id: str) -> Session | None:
        with self._lock, DbSession(self._engine) as db:
            row = db.get(SessionRow, session_id)
            if row is None:
                return None
            turns = db.scalars(
                select(TurnRow).where(TurnRow.session_id == session_id).order_by(TurnRow.turn_index)
            )
            calls = db.scalars(
                select(LLMCallRow)
                .where(LLMCallRow.session_id == session_id)
                .order_by(LLMCallRow.call_index)
            )
            return _to_session(row, list(turns), list(calls))

    def unfinished_session(self, student_id: str) -> Session | None:
        """The student's most recent session that is still in progress, if any."""
        with self._lock, DbSession(self._engine) as db:
            session_id = db.scalar(
                select(SessionRow.session_id)
                .where(
                    SessionRow.student_id == student_id,
                    SessionRow.state == State.IN_PROGRESS.value,
                )
                .order_by(SessionRow.started_at.desc())
                .limit(1)
            )
        return self.get(session_id) if session_id else None

    def save(self, session: Session) -> None:
        """Update the session and upsert its turns and calls. Turns and calls are never removed.

        Only succeeds if nobody else saved the session since it was loaded; otherwise raises
        StaleSession and changes nothing. This holds across threads and server processes.
        """
        row = _session_row(session)
        fields = {c.key: getattr(row, c.key) for c in SessionRow.__table__.columns}
        fields["version"] = session.version + 1
        with self._lock, DbSession(self._engine) as db, db.begin():
            result = db.execute(
                update(SessionRow)
                .where(
                    SessionRow.session_id == session.session_id,
                    SessionRow.version == session.version,
                )
                .values(**fields)
            )
            if result.rowcount != 1:
                raise StaleSession("session was changed by another request")
            for child in _turn_rows(session) + _call_rows(session):
                db.merge(child)
        session.version += 1

    def close(self) -> None:
        self._engine.dispose()


def _session_row(session: Session) -> SessionRow:
    return SessionRow(
        session_id=session.session_id,
        student_id=session.student_id,
        state=session.state.value,
        started_at=session.started_at,
        updated_at=session.updated_at,
        turn_count=session.turn_count,
        feedback=session.feedback.model_dump(mode="json") if session.feedback else None,
        version=session.version,
    )


def _turn_rows(session: Session) -> list[TurnRow]:
    return [
        TurnRow(
            session_id=session.session_id,
            turn_index=i,
            kind=turn.kind,
            question_id=turn.question_id,
            question_text=turn.text,
            answer_text=turn.answer,
            asked_at=turn.asked_at,
            answered_at=turn.answered_at,
        )
        for i, turn in enumerate(session.turns)
    ]


def _call_rows(session: Session) -> list[LLMCallRow]:
    return [
        LLMCallRow(
            session_id=session.session_id,
            call_index=i,
            purpose=call.purpose,
            model=call.model,
            input_tokens=call.input_tokens,
            output_tokens=call.output_tokens,
            cost_usd=call.cost_usd,
            created_at=call.at,
        )
        for i, call in enumerate(session.llm_calls)
    ]


def _to_session(row: SessionRow, turns: list[TurnRow], calls: list[LLMCallRow]) -> Session:
    return Session(
        session_id=row.session_id,
        student_id=row.student_id,
        state=State(row.state),
        started_at=row.started_at,
        updated_at=row.updated_at,
        turn_count=row.turn_count,
        feedback=Feedback.model_validate(row.feedback) if row.feedback else None,
        version=row.version,
        turns=[
            Turn(
                kind=t.kind,
                question_id=t.question_id,
                text=t.question_text,
                asked_at=t.asked_at,
                answer=t.answer_text,
                answered_at=t.answered_at,
            )
            for t in turns
        ],
        llm_calls=[
            LLMCall(
                purpose=c.purpose,
                model=c.model,
                input_tokens=c.input_tokens,
                output_tokens=c.output_tokens,
                cost_usd=c.cost_usd,
                at=c.created_at,
            )
            for c in calls
        ],
    )
