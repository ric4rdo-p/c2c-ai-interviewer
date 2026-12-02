"""Demo login: user ID + password, then an HttpOnly cookie."""

import pytest
import sqlalchemy as sa

from app.core.login import MAX_FAILED_LOGINS
from tests.conftest import PASSWORD, STUDENT, log_in

WRONG = "user ID or password is wrong"


def test_login_sets_an_httponly_strict_cookie(make_client):
    client = make_client(logged_in=False)
    r = log_in(client)
    assert r.status_code == 200 and r.json() == {"user_id": STUDENT}
    cookie = r.headers["set-cookie"].lower()
    assert "c2c_login=" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    assert PASSWORD not in r.text
    assert client.get("/auth/me").json() == {"user_id": STUDENT}


@pytest.mark.parametrize(
    "user_id, password",
    [
        (STUDENT, "wrong-password-1"),  # wrong password
        ("c2c-9999", PASSWORD),  # unknown user
    ],
)
def test_every_wrong_part_gives_the_same_401(make_client, user_id, password):
    client = make_client(logged_in=False)
    r = log_in(client, user_id, password)
    assert r.status_code == 401 and r.json() == {"detail": WRONG}
    assert "set-cookie" not in r.headers
    assert client.get("/auth/me").status_code == 401


def test_login_input_is_validated(make_client):
    client = make_client(logged_in=False)
    assert client.post("/auth/login", json={"user_id": STUDENT}).status_code == 422
    too_long = {"user_id": STUDENT, "password": "x" * 129}
    assert client.post("/auth/login", json=too_long).status_code == 422


def test_lockout_after_repeated_failures_then_unlocks(make_client, clock):
    client = make_client(logged_in=False)
    for _ in range(MAX_FAILED_LOGINS):
        assert log_in(client, password="wrong-password-1").status_code == 401
    assert log_in(client).status_code == 401  # right password, but locked
    clock.advance(15 * 60 + 1)
    assert log_in(client).status_code == 200


def test_success_resets_the_failure_count(make_client):
    client = make_client(logged_in=False)
    for _ in range(MAX_FAILED_LOGINS - 1):
        log_in(client, password="wrong-password-1")
    assert log_in(client).status_code == 200
    log_in(client, password="wrong-password-1")
    assert log_in(client).status_code == 200  # not locked: the count started over


def test_logout_ends_the_login(client):
    cookie = client.cookies.get("c2c_login")
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me").status_code == 401
    client.cookies.set("c2c_login", cookie)  # replaying the old cookie doesn't work either
    assert client.get("/auth/me").status_code == 401


def test_login_expires(client, clock):
    clock.advance(8 * 3600)
    assert client.get("/auth/me").status_code == 401


def test_posts_from_another_origin_are_refused(make_client):
    client = make_client(frontend_origin="https://front.example")
    evil = {"Origin": "https://evil.example"}
    assert client.post("/sessions", headers=evil).status_code == 403
    login = {"user_id": STUDENT, "password": PASSWORD}
    assert client.post("/auth/login", json=login, headers=evil).status_code == 403
    ok = {"Origin": "https://front.example"}
    assert client.post("/sessions", headers=ok).status_code == 201


def test_database_holds_only_hashes(client):
    engine = client.app.state.repository.engine
    with engine.connect() as db:
        user = db.execute(sa.text("select * from users")).mappings().first()
        token = db.execute(sa.text("select * from login_tokens")).mappings().first()
    assert PASSWORD not in str(dict(user)) and user["password_hash"].startswith("scrypt$")
    assert client.cookies.get("c2c_login") not in str(dict(token))


def test_reset_password_ends_logins_and_clears_lockout(client):
    logins = client.app.state.logins
    logins.reset_password(STUDENT, "new-fake-password")
    assert client.get("/auth/me").status_code == 401
    assert log_in(client).status_code == 401
    assert log_in(client, password="new-fake-password").status_code == 200


def test_new_user_ids_count_up(client):
    assert client.app.state.logins.create_user(PASSWORD) == "c2c-0003"
