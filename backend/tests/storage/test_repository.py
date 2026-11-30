import json
from datetime import timedelta
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from app.storage.records import DimensionScore, Evidence, Feedback, LLMCall, Turn
from app.storage.repository import SessionRepository
from tests.factories import NOW, make_session

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def full_session(session_id: str = "s1"):
    """A fake session with answered turns, an open follow-up, an LLM call and feedback."""
    session = make_session(session_id)
    later = NOW + timedelta(minutes=2)
    session.turns = [
        Turn(
            kind="question",
            question_id="b1",
            text="Tell me about yourself.",
            asked_at=NOW,
            answer="I'm <PERSON>, a junior who likes Python.",
            answered_at=later,
        ),
        Turn(kind="follow_up", text="What did you build with it?", asked_at=later),
    ]
    session.turn_count = 1
    session.llm_calls = [
        LLMCall(
            purpose="analyze",
            model="gpt-6-luna",
            input_tokens=2000,
            output_tokens=500,
            cost_usd=0.00045,
            at=later,
        )
    ]
    session.feedback = Feedback(
        dimensions=[
            DimensionScore(
                dimension="communication_clarity",
                level="solid",
                evidence=[Evidence(quote="a junior who likes Python", turn_index=0)],
            )
        ]
    )
    return session


def migrate(tmp_path, monkeypatch, revision: str = "head") -> str:
    url = f"sqlite:///{tmp_path / 't.db'}"
    monkeypatch.setenv("AI_INTERVIEWER_DATABASE_URL", url)
    command.upgrade(Config(str(ALEMBIC_INI)), revision)
    return url


def test_round_trip_keeps_everything():
    repository = SessionRepository("sqlite://")
    repository.create_schema()
    session = full_session()
    repository.create(session)
    loaded = repository.get("s1")
    assert loaded == session
    assert loaded.started_at.tzinfo is not None  # SQLite drops time zones; we put them back
    assert repository.get("missing") is None


def test_save_adds_answers_and_new_turns():
    repository = SessionRepository("sqlite://")
    repository.create_schema()
    session = full_session()
    repository.create(session)
    session.turns[1].answer, session.turns[1].answered_at = "A <PERSON> app.", NOW
    session.turns.append(Turn(kind="question", question_id="t2", text="Next?", asked_at=NOW))
    session.turn_count = 2
    repository.save(session)
    assert repository.get("s1") == session


def test_turns_and_calls_are_rows_you_can_query(tmp_path, monkeypatch):
    url = migrate(tmp_path, monkeypatch)
    repository = SessionRepository(url)
    repository.create(full_session("s1"))
    repository.create(full_session("s2"))
    repository.close()
    with sa.create_engine(url).connect() as db:
        answers = db.execute(
            sa.text("SELECT session_id, answer_text FROM turns WHERE question_id = 'b1'")
        ).all()
        total = db.execute(sa.text("SELECT SUM(cost_usd) FROM llm_calls")).scalar()
    assert sorted(a.session_id for a in answers) == ["s1", "s2"]
    assert total == 0.0009


def test_migrated_database_survives_reopen(tmp_path, monkeypatch):
    url = migrate(tmp_path, monkeypatch)
    first = SessionRepository(url)
    first.create(full_session())
    first.close()
    assert SessionRepository(url).get("s1") == full_session()
    command.check(Config(str(ALEMBIC_INI)))  # fails if tables.py and migrations disagree


def test_migration_moves_old_json_sessions_into_tables(tmp_path, monkeypatch):
    url = migrate(tmp_path, monkeypatch, "0001")
    old = full_session()
    with sa.create_engine(url).begin() as db:
        db.execute(
            sa.text(
                "INSERT INTO sessions VALUES "
                "(:id, :student, :track, :state, :started, :updated, :data)"
            ),
            {
                "id": old.session_id,
                "student": old.student_id,
                "track": old.track,
                "state": old.state.value,
                "started": old.started_at.isoformat(),
                "updated": old.updated_at.isoformat(),
                "data": json.dumps(old.model_dump(mode="json")),
            },
        )
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    assert SessionRepository(url).get("s1") == old
