from pathlib import Path

from alembic import command
from alembic.config import Config

from app.storage.repository import SessionRepository
from tests.factories import make_session

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def test_round_trip():
    repository = SessionRepository("sqlite://")
    repository.create_schema()
    session = make_session()
    repository.create(session)
    assert repository.get("s1") == session
    session.turn_count = 3
    repository.save(session)
    assert repository.get("s1").turn_count == 3
    assert repository.get("missing") is None


def test_migrated_database_survives_reopen(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 't.db'}"
    monkeypatch.setenv("AI_INTERVIEWER_DATABASE_URL", url)
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    first = SessionRepository(url)
    first.create(make_session())
    first.close()
    assert SessionRepository(url).get("s1").student_id == "stu-1"
    command.check(Config(str(ALEMBIC_INI)))  # fails if tables.py and migrations disagree
