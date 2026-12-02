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
PASSWORD = "fake-password-1"  # every fake test user has this password
STUDENT, OTHER_STUDENT = "c2c-0001", "c2c-0002"  # created in this order by make_client


def fake_settings(**overrides) -> Settings:
    """Settings for tests. Ignores any local backend/.env so tests behave the same everywhere."""
    values = {"database_url": "sqlite://", "access_codes": CODES} | overrides
    return Settings(_env_file=None, **values)


def log_in(client: TestClient, user_id: str = STUDENT, code: str = "code-1", password=PASSWORD):
    return client.post(
        "/auth/login", json={"access_code": code, "user_id": user_id, "password": password}
    )


@pytest.fixture
def make_client(clock):
    """A client on a fresh app with two fake users. Logged in as STUDENT unless told not to."""

    def _make(logged_in: bool = True, **overrides) -> TestClient:
        app = create_app(fake_settings(**overrides), clock=clock)
        app.state.repository.create_schema()
        for _ in (STUDENT, OTHER_STUDENT):
            app.state.logins.create_user(PASSWORD)
        client = TestClient(app)
        if logged_in:
            assert log_in(client).status_code == 200
        return client

    return _make


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()


@pytest.fixture
def other_client(client) -> TestClient:
    """A second student, logged in on the same app as `client`."""
    other = TestClient(client.app)
    assert log_in(other, OTHER_STUDENT, "code-2").status_code == 200
    return other
