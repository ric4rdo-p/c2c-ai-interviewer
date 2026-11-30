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


@pytest.fixture
def make_client(clock):
    def _make(**overrides) -> TestClient:
        app = create_app(Settings(database_url="sqlite://", **overrides), clock=clock)
        app.state.repository.create_schema()
        return TestClient(app)

    return _make


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()
