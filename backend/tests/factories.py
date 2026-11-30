"""Fake session data shared by tests."""

from datetime import UTC, datetime

from app.storage.records import Session, State

NOW = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)


def make_session(session_id: str = "s1") -> Session:
    return Session(
        session_id=session_id,
        student_id="stu-1",
        track="ml",
        state=State.IN_PROGRESS,
        started_at=NOW,
        updated_at=NOW,
    )
