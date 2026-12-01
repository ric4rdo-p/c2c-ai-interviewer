from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app


class FakeClock:
    """A controllable clock so tests can move time forward without waiting."""

    def __init__(self) -> None:
        self.t = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.t

    def advance(self, seconds: int) -> None:
        self.t += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


CODES = frozenset({"code-1", "code-2"})  # fake pilot access codes


def fake_settings(**overrides) -> Settings:
    """Settings for tests. Ignores any local backend/.env so tests behave the same everywhere."""
    values = {"database_url": "sqlite://", "access_codes": CODES} | overrides
    return Settings(_env_file=None, **values)


@pytest.fixture
def make_client(clock):
    def _make(**overrides) -> TestClient:
        app = create_app(fake_settings(**overrides), clock=clock)
        app.state.repository.create_schema()
        return TestClient(app, headers={"X-Access-Code": "code-1"})

    return _make


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()
