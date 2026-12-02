import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.interview.service as service
from app.api.routes import add_error_handlers
from app.interview.cost import UnknownModel
from app.interview.service import SessionNotFound
from app.main import create_app
from app.privacy.redaction import WITHHELD, RedactedText
from app.storage.records import State
from app.storage.repository import StaleSession
from tests.conftest import fake_settings

OTHER = {"X-Access-Code": "code-2"}  # a second fake student


def start(client, headers=None):
    r = client.post("/sessions", headers=headers)
    assert r.status_code in (200, 201), r.text
    return r.json()


def run_to_end(client, sid, limit=50):
    """Answer until the API says end. Returns the number of answers given."""
    for n in range(1, limit + 1):
        r = client.post(f"/sessions/{sid}/answers", json={"text": f"answer {n}"})
        assert r.status_code == 200, r.text
        if r.json()["next"]["type"] == "end":
            return n
    raise AssertionError("interview never ended")


def test_start_returns_first_question(client):
    body = start(client)
    assert body["state"] == "in_progress"
    assert body["turn_count"] == 0
    assert body["next"]["type"] == "question" and body["next"]["text"]


# --- access codes ---


@pytest.mark.parametrize("headers", [{"X-Access-Code": ""}, {"X-Access-Code": "wrong"}])
def test_missing_or_wrong_access_code_is_401(client, headers):
    assert client.post("/sessions", headers=headers).status_code == 401
    del client.headers["X-Access-Code"]
    assert client.post("/sessions").status_code == 401


def test_no_access_codes_configured_lets_no_one_in(make_client):
    assert make_client(access_codes=frozenset()).post("/sessions").status_code == 401


def test_students_cannot_reach_each_others_sessions(client):
    sid = start(client)["session_id"]
    for method, path, body in [
        ("get", f"/sessions/{sid}", None),
        ("post", f"/sessions/{sid}/answers", {"text": "not mine"}),
        ("post", f"/sessions/{sid}/end", None),
        ("post", f"/sessions/{sid}/feedback", None),
        ("get", f"/sessions/{sid}/feedback", None),
    ]:
        kwargs = {"headers": OTHER} | ({"json": body} if body else {})
        assert getattr(client, method)(path, **kwargs).status_code == 404
    assert client.get(f"/sessions/{sid}").json()["turn_count"] == 0  # nothing changed


def test_stored_student_id_is_opaque(client):
    sid = start(client)["session_id"]
    stored = client.app.state.repository.get(sid)
    assert stored.student_id != "code-1" and len(stored.student_id) == 32
    assert "code-1" not in client.get(f"/sessions/{sid}").text


# --- the interview ---


def test_unknown_session_is_404(client):
    for method, path in [
        ("get", "/sessions/nope"),
        ("post", "/sessions/nope/end"),
        ("post", "/sessions/nope/feedback"),
        ("get", "/sessions/nope/feedback"),
    ]:
        assert getattr(client, method)(path).status_code == 404
    assert client.post("/sessions/nope/answers", json={"text": "hi"}).status_code == 404


def test_answer_validation(client):
    sid = start(client)["session_id"]
    assert client.post(f"/sessions/{sid}/answers", json={"text": ""}).status_code == 422
    assert client.post(f"/sessions/{sid}/answers", json={"text": "x" * 5001}).status_code == 422


def test_full_interview_follows_plan_and_ends(client):
    sid = start(client)["session_id"]
    answers = run_to_end(client, sid)
    # 6 planned questions, each with one follow-up
    assert answers == 12
    view = client.get(f"/sessions/{sid}").json()
    assert view["state"] == "awaiting_feedback" and view["turn_count"] == 12


def test_turn_cap_is_configurable(make_client):
    client = make_client(max_turns=3)
    sid = start(client)["session_id"]
    assert run_to_end(client, sid) == 3


def test_failed_redaction_keeps_the_question_open(client, monkeypatch):
    sid = start(client)["session_id"]
    monkeypatch.setattr(service, "redact", lambda text, kind: RedactedText(WITHHELD, "uncertain"))
    r = client.post(f"/sessions/{sid}/answers", json={"text": "my answer"})
    assert r.status_code == 503 and "send it again" in r.json()["detail"]
    view = client.get(f"/sessions/{sid}").json()
    assert view["turn_count"] == 0 and view["current"]["type"] == "question"
    assert WITHHELD not in client.app.state.repository.get(sid).model_dump_json()

    monkeypatch.setattr(service, "redact", lambda text, kind: RedactedText(text, "ok"))
    assert client.post(f"/sessions/{sid}/answers", json={"text": "again"}).status_code == 200
    assert client.get(f"/sessions/{sid}").json()["turn_count"] == 1


def test_only_redacted_text_is_stored(client, monkeypatch):
    monkeypatch.setattr(service, "redact", lambda text, kind: RedactedText("<REDACTED>", "ok"))
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/answers", json={"text": "my name is Jordan Lee"})
    stored = client.app.state.repository.get(sid).model_dump_json()
    assert "Jordan" not in stored and "<REDACTED>" in stored


# --- leaving and coming back, and overlapping requests ---


def test_session_never_times_out(client, clock):
    sid = start(client)["session_id"]
    clock.advance(7 * 24 * 3600)  # gone for a week
    assert client.get(f"/sessions/{sid}").json()["state"] == "in_progress"
    assert client.post(f"/sessions/{sid}/answers", json={"text": "back"}).status_code == 200


def test_starting_again_resumes_where_they_left_off(client, clock):
    first = start(client)
    sid = first["session_id"]
    client.post(f"/sessions/{sid}/answers", json={"text": "answer 1"})
    waiting = client.get(f"/sessions/{sid}").json()["current"]
    clock.advance(3 * 3600)
    r = client.post("/sessions")
    assert r.status_code == 200
    body = r.json()
    assert body["resumed"] is True and body["session_id"] == sid
    assert body["turn_count"] == 1 and body["next"] == waiting
    assert first["resumed"] is False


def test_new_session_after_finishing_or_for_another_student(client):
    sid = start(client)["session_id"]
    other = start(client, headers=OTHER)
    assert other["resumed"] is False and other["session_id"] != sid
    client.post(f"/sessions/{sid}/end")
    again = start(client)
    assert again["resumed"] is False and again["session_id"] != sid


def test_two_starts_at_once_give_one_session(client, monkeypatch):
    sid = start(client)["session_id"]
    repository = client.app.state.repository
    # The second start checks before the first one has saved, so it sees no open session.
    monkeypatch.setattr(repository, "unfinished_session", _none_once(repository))
    body = start(client)
    assert body["resumed"] is True and body["session_id"] == sid


def test_overlapping_save_is_refused_with_safe_message(client, monkeypatch):
    sid = start(client)["session_id"]

    def stale(session):
        raise StaleSession("internal detail")

    monkeypatch.setattr(client.app.state.repository, "save", stale)
    r = client.post(f"/sessions/{sid}/answers", json={"text": "double click"})
    assert r.status_code == 409 and "another request" in r.json()["detail"]


# --- feedback ---


def test_end_then_feedback_completes_session(client):
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/answers", json={"text": "first answer"})
    assert client.post(f"/sessions/{sid}/feedback").status_code == 409  # not ended yet
    assert client.post(f"/sessions/{sid}/end").json()["state"] == "awaiting_feedback"
    fb = client.post(f"/sessions/{sid}/feedback")
    assert fb.status_code == 200
    body = fb.json()
    assert body["state"] == "complete" and body["feedback"]["dimensions"]
    assert client.post(f"/sessions/{sid}/feedback").json() == body  # repeatable, not rescored
    assert client.get(f"/sessions/{sid}/feedback").json() == body


def test_provider_failure_then_retry_keeps_feedback_and_usage_consistent(client, monkeypatch):
    sid = start(client)["session_id"]
    path = f"/sessions/{sid}/answers"

    def unavailable(*_args, **_kwargs):
        raise service.EvaluationError("api", "private provider message")

    with monkeypatch.context() as patch:
        patch.setattr(service, "assess", unavailable)
        response = client.post(path, json={"text": "I tested the change."})
    assert response.status_code == 503
    assert "private provider message" not in response.text
    assert client.get(f"/sessions/{sid}").json()["turn_count"] == 0
    assert client.post(path, json={"text": "I tested the change."}).status_code == 200
    client.post(f"/sessions/{sid}/end").raise_for_status()
    feedback = client.post(f"/sessions/{sid}/feedback").json()["feedback"]
    dimension = feedback["dimensions"][0]
    assert dimension["dimension"] == "communication"
    assert dimension["evidence"][0]["turn_index"] == 0
    assert dimension["evidence"][0]["quote"] in "I tested the change."
    stored = client.app.state.repository.get(sid)
    assert len(stored.llm_calls) == 2
    assert all(call.model == "gemini-3.1-flash-lite" for call in stored.llm_calls)


def test_get_feedback_changes_nothing(client):
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/end")
    assert client.get(f"/sessions/{sid}/feedback").status_code == 409
    assert client.get(f"/sessions/{sid}").json()["state"] == "awaiting_feedback"


def test_feedback_is_scored_only_once_at_a_time(client, clock):
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/end")
    _set_state(client, sid, State.SCORING)  # another request is scoring right now
    r = client.post(f"/sessions/{sid}/feedback")
    assert r.status_code == 409 and "already being generated" in r.json()["detail"]
    clock.advance(301)  # that request never finished
    assert client.post(f"/sessions/{sid}/feedback").json()["state"] == "complete"


def test_failed_scoring_can_be_retried(make_client, monkeypatch):
    client = make_client()
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/end")

    def broken(session):
        raise RuntimeError("llm down")

    monkeypatch.setattr(service, "score", broken)
    with pytest.raises(RuntimeError):
        client.post(f"/sessions/{sid}/feedback")
    assert client.get(f"/sessions/{sid}").json()["state"] == "awaiting_feedback"
    monkeypatch.undo()
    assert client.post(f"/sessions/{sid}/feedback").json()["state"] == "complete"


def test_blocked_actions_return_409(client):
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/end")
    assert client.post(f"/sessions/{sid}/end").status_code == 409  # already ended
    assert client.post(f"/sessions/{sid}/answers", json={"text": "late"}).status_code == 409
    client.post(f"/sessions/{sid}/feedback")  # moves to complete
    assert client.post(f"/sessions/{sid}/answers", json={"text": "later"}).status_code == 409
    assert client.post(f"/sessions/{sid}/end").status_code == 409


# --- other ---


def test_session_view_does_not_show_cost(client):
    sid = start(client)["session_id"]
    view = client.get(f"/sessions/{sid}").json()
    assert "cost_usd" not in view and "llm_calls" not in view


def test_cors_allows_only_configured_origin(make_client):
    client = make_client(frontend_origin="https://front.example")
    allowed = client.options(
        "/sessions",
        headers={
            "Origin": "https://front.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Access-Code",
        },
    )
    other = client.get("/sessions/nope", headers={"Origin": "https://other.example"})
    assert allowed.headers["access-control-allow-origin"] == "https://front.example"
    assert "x-access-code" in allowed.headers["access-control-allow-headers"].lower()
    assert "access-control-allow-origin" not in other.headers


def test_app_refuses_to_start_without_a_price_for_its_model():
    with pytest.raises(UnknownModel):
        create_app(fake_settings(llm_model="unpriced-model"))


def test_subclassed_errors_get_their_parents_status():
    class GoneForGood(SessionNotFound):
        pass

    app = FastAPI()
    add_error_handlers(app)

    @app.get("/x")
    def boom():
        raise GoneForGood("gone")

    assert TestClient(app).get("/x").status_code == 404


def _none_once(repository):
    real = repository.unfinished_session
    calls = []

    def fake(student_id):
        calls.append(student_id)
        return None if len(calls) == 1 else real(student_id)

    return fake


def _set_state(client, sid, state):
    repository = client.app.state.repository
    session = repository.get(sid)
    session.state = state
    repository.save(session)
