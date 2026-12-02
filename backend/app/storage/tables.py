"""SQLAlchemy tables. Every change here needs an Alembic migration.

One row per interview in `sessions`, one row per question and answer in `turns`, and one row
per LLM call in `llm_calls`. Feedback is nested and always read whole, so it stays JSON.
Demo logins use `users` and `login_tokens`; they hold hashes, never a password or a token.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    Dialect,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


class UtcDateTime(TypeDecorator[datetime]):
    """Stores times in UTC and always reads them back with a time zone. SQLite drops the
    time zone on its own; Postgres keeps it. This makes both behave the same."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return value.astimezone(UTC) if value else None

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    pass


OPEN = text("state = 'in_progress'")


class SessionRow(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        Index("idx_sessions_student", "student_id", "started_at"),
        # At most one unfinished interview per student, even if two starts race.
        Index(
            "uq_sessions_one_open_per_student",
            "student_id",
            unique=True,
            sqlite_where=OPEN,
            postgresql_where=OPEN,
        ),
    )

    session_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(128))
    state: Mapped[str] = mapped_column(String(32))
    started_at: Mapped[datetime] = mapped_column(UtcDateTime)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)
    turn_count: Mapped[int] = mapped_column(Integer)
    feedback: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer)  # bumped on every save


class TurnRow(Base):
    """One question or follow-up asked, and the student's redacted answer to it."""

    __tablename__ = "turns"
    __table_args__ = (Index("idx_turns_question", "question_id"),)

    session_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("sessions.session_id"), primary_key=True
    )
    turn_index: Mapped[int] = mapped_column(Integer, primary_key=True)  # 0, 1, 2... in order
    kind: Mapped[str] = mapped_column(String(16))  # question or follow_up
    question_id: Mapped[str | None] = mapped_column(String(32))  # null for follow-ups
    question_text: Mapped[str] = mapped_column(Text)
    answer_text: Mapped[str | None] = mapped_column(Text)  # redacted text only
    asked_at: Mapped[datetime] = mapped_column(UtcDateTime)
    answered_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class LLMCallRow(Base):
    """One LLM call: counts and cost, never text."""

    __tablename__ = "llm_calls"

    session_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("sessions.session_id"), primary_key=True
    )
    call_index: Mapped[int] = mapped_column(Integer, primary_key=True)  # 0, 1, 2... in order
    purpose: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    input_tokens: Mapped[int] = mapped_column(Integer)
    output_tokens: Mapped[int] = mapped_column(Integer)
    cost_usd: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class UserRow(Base):
    """A demo login account. Holds a password hash, never the password."""

    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    failed_logins: Mapped[int] = mapped_column(Integer)
    locked_until: Mapped[datetime | None] = mapped_column(UtcDateTime)


class LoginTokenRow(Base):
    """One login. The cookie holds the token; only its hash is stored."""

    __tablename__ = "login_tokens"
    __table_args__ = (Index("idx_login_tokens_user", "user_id"),)

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.user_id"))
    code_hash: Mapped[str] = mapped_column(String(64))  # the access code used to log in
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
