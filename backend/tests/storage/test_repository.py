import json
from datetime import timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

from app.core.settings import BACKEND_DIR, Settings
from app.storage.records import DimensionScore, Evidence, Feedback, LLMCall, State, Turn
from app.storage.repository import AlreadyOpen, SessionRepository, StaleSession
from tests.factories import NOW, make_session

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def full_session(session_id: str = "s1"):
    """A fake session with answered turns, an open follow-up, an LLM call and feedback."""
    session = make_session(session_id)
    session.student_id = f"student-{session_id}"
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
    monkeypatch.setenv("DATABASE_URL", url)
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


def test_out_of_date_copy_cannot_overwrite_newer_data():
    repository = SessionRepository("sqlite://")
    repository.create_schema()
    repository.create(full_session())
    first, second = repository.get("s1"), repository.get("s1")  # two requests load at once
    first.turn_count = 5
    repository.save(first)
    second.turn_count = 9
    with pytest.raises(StaleSession):
        repository.save(second)
    assert repository.get("s1").turn_count == 5


def test_one_open_session_per_student():
    repository = SessionRepository("sqlite://")
    repository.create_schema()
    repository.create(full_session("s1"))
    duplicate = full_session("s2")
    duplicate.student_id = "student-s1"
    with pytest.raises(AlreadyOpen):
        repository.create(duplicate)
    finished = repository.get("s1")
    finished.state = State.COMPLETE
    repository.save(finished)
    repository.create(duplicate)  # fine once the first one is over
    assert repository.unfinished_session("student-s1").session_id == "s2"


def test_relative_sqlite_path_is_inside_backend(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # start the app from some other folder
    url = Settings(_env_file=None, database_url="sqlite:///data/x.db").database_url
    # Compare the decoded path: on Windows the URL string percent-encodes "C:" and backslashes.
    assert make_url(url).database == str(BACKEND_DIR / "data" / "x.db")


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
                "INSERT INTO sessions VALUES (:id, :student, :state, :started, :updated, :data)"
            ),
            {
                "id": old.session_id,
                "student": old.student_id,
                "state": old.state.value,
                "started": old.started_at.isoformat(),
                "updated": old.updated_at.isoformat(),
                "data": json.dumps(old.model_dump(mode="json")),
            },
        )
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    assert SessionRepository(url).get("s1") == old
