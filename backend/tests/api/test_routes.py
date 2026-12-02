import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.interview.service as service
from app.api.routes import add_error_handlers
from app.interview.cost import UnknownModel
from app.interview.plan import InterviewPlan
from app.interview.service import SessionNotFound
from app.main import create_app
from app.privacy.redaction import WITHHELD, RedactedText
from app.storage.records import State
from app.storage.repository import StaleSession
from tests.conftest import STUDENT, fake_settings, log_in


def start(client):
    r = client.post("/sessions")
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


# --- login (more in test_login.py) ---


def test_not_logged_in_is_401(make_client):
    client = make_client(logged_in=False)
    assert client.post("/sessions").status_code == 401
    client.cookies.set("c2c_login", "made-up-token")
    assert client.post("/sessions").status_code == 401


def test_students_cannot_reach_each_others_sessions(client, other_client):
    sid = start(client)["session_id"]
    for method, path, body in [
        ("get", f"/sessions/{sid}", None),
        ("post", f"/sessions/{sid}/answers", {"text": "not mine"}),
        ("post", f"/sessions/{sid}/end", None),
        ("post", f"/sessions/{sid}/feedback", None),
        ("get", f"/sessions/{sid}/feedback", None),
    ]:
        kwargs = {"json": body} if body else {}
        assert getattr(other_client, method)(path, **kwargs).status_code == 404
    assert client.get(f"/sessions/{sid}").json()["turn_count"] == 0  # nothing changed


def test_stored_student_id_is_opaque(client):
    sid = start(client)["session_id"]
    stored = client.app.state.repository.get(sid)
    assert stored.student_id != STUDENT and len(stored.student_id) == 32
    assert STUDENT not in client.get(f"/sessions/{sid}").text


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
    # Each of the three main questions can have its own follow-up.
    assert answers == 6
    view = client.get(f"/sessions/{sid}").json()
    assert view["state"] == "awaiting_feedback" and view["turn_count"] == 6


@pytest.mark.parametrize("followup_limit", [0, 1, 2])
def test_demo_sequence_and_caps(make_client, followup_limit):
    client = make_client(plan=InterviewPlan(max_follow_ups=followup_limit))
    first = start(client)
    sid = first["session_id"]
    item = first["next"]
    ids, counts = [], []
    while item["type"] != "end":
        if item["type"] == "question":
            ids.append(item["question_id"])
            counts.append(0)
        else:
            counts[-1] += 1
        assert len(ids) + sum(counts) <= 6
        result = client.post(f"/sessions/{sid}/answers", json={"text": "I checked the inputs."})
        result.raise_for_status()
        item = result.json()["next"]
    assert ids == ["b1", "b2", "t1"]
    assert counts == [int(followup_limit > 0)] * 3
    feedback = client.post(f"/sessions/{sid}/feedback").json()["feedback"]
    assert len(feedback["note"].splitlines()) == len(ids) + sum(counts)


@pytest.mark.parametrize(
    "category,expected", [("behavioral", "question"), ("technical", "follow_up")]
)
def test_optional_detail_alone_does_not_extend_a_behavioral_answer(make_client, category, expected):
    client = make_client(plan=InterviewPlan(question_plan=(category, category)))
    sid = start(client)["session_id"]
    result = client.post(f"/sessions/{sid}/answers", json={"text": "I tested the inputs."})
    result.raise_for_status()
    assert result.json()["next"]["type"] == expected


def test_resume_changes_only_the_unanswered_opener(client, other_client):
    sid = start(client)["session_id"]
    path = f"/sessions/{sid}/opener"
    assert other_client.post(path, json={"topic": "project"}).status_code == 404
    assert client.post(path, json={"topic": "arbitrary text"}).status_code == 422
    opener = client.post(path, json={"topic": "project"}).json()
    assert "project" in opener["text"]
    assert start(client)["next"] == opener
    client.post(f"/sessions/{sid}/answers", json={"text": "I built a game."}).raise_for_status()
    assert client.post(path, json={"topic": "work"}).status_code == 409


def test_status_can_be_checked_before_login(make_client):
    client = make_client(logged_in=False)
    assert client.get("/auth/status").json() is None
    assert client.post("/sessions/missing/answers", json={"text": "Hi"}).status_code == 401
    log_in(client).raise_for_status()
    assert client.get("/auth/status").json() == {"user_id": STUDENT}


def test_turn_cap_is_configurable(make_client):
    client = make_client(plan=InterviewPlan(max_turns=3))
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
    assert client.get(f"/sessions/{sid}").status_code == 401  # the login expired...
    assert log_in(client).status_code == 200
    assert (
        client.get(f"/sessions/{sid}").json()["state"] == "in_progress"
    )  # ...the interview didn't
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


def test_new_session_after_finishing_or_for_another_student(client, other_client):
    sid = start(client)["session_id"]
    other = start(other_client)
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


def test_provider_outage_on_final_turn_still_delivers_feedback(make_client, monkeypatch):
    client = make_client(plan=InterviewPlan(max_turns=2))
    sid = start(client)["session_id"]
    path = f"/sessions/{sid}/answers"
    client.post(path, json={"text": "I tested the change."}).raise_for_status()

    def unavailable(*_args, **_kwargs):
        raise service.EvaluationError("api", "private provider message")

    monkeypatch.setattr(service, "assess", unavailable)
    data = {"text": "I checked the output.", "expected_turn": 1}
    result = client.post(path + "/stream", json=data)
    events = [json.loads(line) for line in result.text.splitlines()]
    assert events[0]["type"] == "processing"
    assert events[-1]["answer"]["next"]["type"] == "end"
    assert client.post(path + "/stream", json=data).status_code == 409
    feedback = client.post(f"/sessions/{sid}/feedback").json()["feedback"]
    assert "Scoring was unavailable" not in feedback["note"]
    assert "Turn 2: Explain what changed" in feedback["note"]
    assert feedback["dimensions"][0]["evidence"][1]["turn_index"] == 1
    assert "private provider" not in str(feedback)
    assert feedback["dimensions"][0]["evidence"][0]["turn_index"] == 0


def test_feedback_after_persistent_outage(make_client, monkeypatch):
    client = make_client(plan=InterviewPlan(max_follow_ups=0))
    sid = start(client)["session_id"]

    def offline(*args, **kwargs):
        raise service.EvaluationError("api", "transport error")

    monkeypatch.setattr(service, "assess", offline)
    real_recovery = service.recover_missed
    monkeypatch.setattr(service, "recover_missed", offline)
    client.post(f"/sessions/{sid}/answers", json={"text": "An example."}).raise_for_status()
    client.post(f"/sessions/{sid}/end").raise_for_status()
    result = client.post(f"/sessions/{sid}/feedback")
    result.raise_for_status()
    feedback = result.json()["feedback"]
    assert not feedback["note"] and not feedback["dimensions"] and not feedback["grows"]
    assert feedback["can_retry"] and "decision" in feedback["practice_tips"][0]
    assert len(feedback["glows"]) == 1 and feedback["glows"][0]["quote"] is None
    assert client.get(f"/sessions/{sid}/feedback").json()["feedback"] == feedback
    monkeypatch.setattr(service, "recover_missed", real_recovery)
    retried = client.post(f"/sessions/{sid}/feedback?retry_missing=true").json()["feedback"]
    assert retried["dimensions"][0]["evidence"][0]["rationale"]
    assert retried["grows"] and not retried["can_retry"] and not retried["practice_tips"]


def test_resume_opener_uses_redacted_project_and_is_stable(client):
    sid = start(client)["session_id"]
    path = f"/sessions/{sid}/opener"
    data = {"resume_text": "PROJECTS\nRecipe Scaler | Python"}
    first = client.post(path, json=data).json()
    assert "Recipe Scaler" in first["text"]
    assert client.post(path, json=data).json() == first


def test_capped_turn_streams_next_question_before_result(make_client):
    client = make_client(plan=InterviewPlan(max_follow_ups=0))
    sid = start(client)["session_id"]
    response = client.post(
        f"/sessions/{sid}/answers/stream", json={"text": "I like coding.", "expected_turn": 0}
    )
    events = [json.loads(line) for line in response.text.splitlines()]
    assert [e["type"] for e in events] == ["processing", "preview", "result"]
    assert events[1]["text"] == events[2]["answer"]["next"]["text"]


def test_feedback_identifies_questions_and_follow_ups(client):
    sid = start(client)["session_id"]
    path = f"/sessions/{sid}"
    first = client.post(path + "/opener", json={"topic": "project"}).json()
    follow = client.post(path + "/answers", json={"text": "We made something."}).json()["next"]
    second = client.post(path + "/answers", json={"text": "I built the tool."}).json()["next"]
    client.post(path + "/answers", json={"text": "I tested the change."}).raise_for_status()
    client.post(path + "/end").raise_for_status()
    feedback = client.post(path + "/feedback").json()["feedback"]
    assert feedback["questions"][:3] == [
        {"number": 1, "kind": "question", "text": first["text"]},
        {"number": 1, "kind": "follow_up", "text": follow["text"]},
        {"number": 2, "kind": "question", "text": second["text"]},
    ]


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
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    other = client.get("/sessions/nope", headers={"Origin": "https://other.example"})
    assert allowed.headers["access-control-allow-origin"] == "https://front.example"
    assert allowed.headers["access-control-allow-credentials"] == "true"  # the login cookie
    assert "content-type" in allowed.headers["access-control-allow-headers"].lower()
    assert "access-control-allow-origin" not in other.headers


def test_app_refuses_to_start_without_a_price_for_its_model(tmp_path):
    prices = tmp_path / "prices.json"
    prices.write_text(json.dumps({"per_million_tokens": {}}))
    with pytest.raises(UnknownModel):
        create_app(fake_settings(prices_path=prices))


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


def test_luna_streams_follow_up_and_records_model(client):
    sid = start(client)["session_id"]
    response = client.post(
        f"/sessions/{sid}/answers/stream", json={"text": "I worked on it.", "expected_turn": 0}
    )
    response.raise_for_status()
    events = [json.loads(line) for line in response.text.splitlines()]
    assert events[-1]["answer"]["next"]["type"] == "follow_up"
    assert any(event["type"] == "preview" and event["text"] for event in events)
    calls = client.app.state.repository.get(sid).llm_calls
    previews = [e["text"] for e in events if e["type"] == "preview"]
    assert len(previews) > 1 and previews[-1] == events[-1]["answer"]["next"]["text"]
    assert [c.model for c in calls] == ["gpt-6-luna"]


def test_streamed_follow_up_survives_a_later_scoring_failure(client, monkeypatch):
    def invalid_score(*args, **kwargs):
        raise ValueError("Invalid scoring evidence.")

    monkeypatch.setattr("answer_evaluation._validate_evaluation", invalid_score)
    sid = start(client)["session_id"]
    response = client.post(
        f"/sessions/{sid}/answers/stream", json={"text": "Unsure.", "expected_turn": 0}
    )
    response.raise_for_status()
    events = [json.loads(line) for line in response.text.splitlines()]
    result = events[-1]["answer"]["next"]
    assert result["type"] == "follow_up"
    assert [e["text"] for e in events if e["type"] == "preview"][-1] == result["text"]
    assert client.app.state.repository.get(sid).feedback.pending_scores == [0]
    client.post(f"/sessions/{sid}/end").raise_for_status()
    report = client.post(f"/sessions/{sid}/feedback").json()["feedback"]
    assert report["grows"] and not report["can_retry"]


def test_report_saves_a_specific_glow_from_one_answer(client, monkeypatch):
    assess = service.assess
    example = "I tried an empty list"
    praise = "You chose a specific case to test."

    def assess_example(*args, **kwargs):
        evaluation, wording = assess(*args, **kwargs)
        return evaluation.model_copy(update={"glow": praise, "quotes": [example]}), wording

    monkeypatch.setattr(service, "assess", assess_example)
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/answers", json={"text": f"{example} first."}).raise_for_status()
    client.post(f"/sessions/{sid}/end").raise_for_status()
    client.post(f"/sessions/{sid}/feedback").raise_for_status()
    report = client.get(f"/sessions/{sid}/feedback").json()["feedback"]
    assert report["glows"] == [{"text": praise, "turn_index": 0, "quote": example}]


def test_web_factory_uses_the_shared_plan_despite_old_environment(monkeypatch, make_client):
    # make_client installs the mock Luna transport; create the actual Uvicorn factory below.
    monkeypatch.setenv("OPENAI_API_KEY", "fixture-key")
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("ACCESS_CODES", "code-1")
    monkeypatch.setenv("LLM_MODEL", "retired-model")
    monkeypatch.setenv("QUESTION_PLAN", "invalid old format")
    monkeypatch.setenv("QUESTIONS_PATH", "retired-bank.json")
    monkeypatch.setenv("MAX_TURNS", "12")
    monkeypatch.setenv("MAX_FOLLOW_UPS", "0")
    app = create_app()
    app.state.repository.create_schema()
    user_id = app.state.logins.create_user("fake-password-1")
    client = TestClient(app)
    log_in(client, user_id).raise_for_status()
    sid = start(client)["session_id"]
    assert run_to_end(client, sid) == 6
    turns = app.state.repository.get(sid).turns
    assert [turn.question_id for turn in turns if turn.kind == "question"] == ["b1", "b2", "t1"]
    assert [turn.kind for turn in turns] == ["question", "follow_up"] * 3


@pytest.mark.parametrize("key", [None, "  "])
def test_missing_luna_key_is_reported_before_interview(key):
    with pytest.raises(RuntimeError, match="Set OPENAI_API_KEY"):
        create_app(fake_settings(openai_api_key=key))


@pytest.mark.parametrize("kind", ["configuration", "api", "incomplete", "invalid_output"])
def test_provider_failure_does_not_skip_a_follow_up_decision(client, monkeypatch, kind):
    def unavailable(*args, **kwargs):
        raise service.EvaluationError(kind, "private details")

    monkeypatch.setattr(service, "assess", unavailable)
    sid = start(client)["session_id"]
    body = {"text": "I tried an empty list.", "expected_turn": 0}
    response = client.post(f"/sessions/{sid}/answers/stream", json=body)
    events = [json.loads(line) for line in response.text.splitlines()]
    assert events[-1]["type"] == "error" and events[-1]["status"] == 503
    assert "private details" not in response.text
    assert client.get(f"/sessions/{sid}").json()["turn_count"] == 0


def test_recovery_configuration_error_preserves_saved_answers_for_retry(make_client, monkeypatch):
    client = make_client(plan=InterviewPlan(max_follow_ups=0))
    sid = start(client)["session_id"]

    def offline(*args, **kwargs):
        raise service.EvaluationError("api", "test outage")

    def denied(*args, **kwargs):
        raise service.EvaluationError("configuration", "private provider detail")

    monkeypatch.setattr(service, "assess", offline)
    client.post(
        f"/sessions/{sid}/answers", json={"text": "I tested the result."}
    ).raise_for_status()
    client.post(f"/sessions/{sid}/end").raise_for_status()
    with monkeypatch.context() as patch:
        patch.setattr(service, "recover_missed", denied)
        failure = client.post(f"/sessions/{sid}/feedback")
    assert failure.status_code == 503 and "answers are saved" in failure.json()["detail"]
    report = client.post(f"/sessions/{sid}/feedback").json()["feedback"]
    assert report["grows"] and report["dimensions"] and not report["can_retry"]
