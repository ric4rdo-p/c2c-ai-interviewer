import app.interview.service as service
from app.privacy.redaction import RedactedText
from app.storage.records import LLMCall


def start(client, student="stu-1"):
    r = client.post("/sessions", json={"student_id": student})
    assert r.status_code == 201, r.text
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


def test_start_validates_input(client):
    assert client.post("/sessions", json={"student_id": ""}).status_code == 422
    assert client.post("/sessions", json={}).status_code == 422


def test_unknown_session_is_404(client):
    for method, path in [
        ("get", "/sessions/nope"),
        ("post", "/sessions/nope/end"),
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


def test_end_then_feedback_completes_session(client):
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/answers", json={"text": "first answer"})
    assert client.get(f"/sessions/{sid}/feedback").status_code == 409  # not ended yet
    assert client.post(f"/sessions/{sid}/end").json()["state"] == "awaiting_feedback"
    fb = client.get(f"/sessions/{sid}/feedback")
    assert fb.status_code == 200
    body = fb.json()
    assert body["state"] == "complete" and body["feedback"]["dimensions"]
    assert client.get(f"/sessions/{sid}/feedback").status_code == 200  # repeatable once complete


def test_blocked_actions_return_409(client):
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/end")
    assert client.post(f"/sessions/{sid}/end").status_code == 409  # already ended
    assert client.post(f"/sessions/{sid}/answers", json={"text": "late"}).status_code == 409
    client.get(f"/sessions/{sid}/feedback")  # moves to complete
    assert client.post(f"/sessions/{sid}/answers", json={"text": "later"}).status_code == 409
    assert client.post(f"/sessions/{sid}/end").status_code == 409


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
    r = client.post("/sessions", json={"student_id": "stu-1"})
    assert r.status_code == 200
    body = r.json()
    assert body["resumed"] is True and body["session_id"] == sid
    assert body["turn_count"] == 1 and body["next"] == waiting
    assert first["resumed"] is False


def test_new_session_after_finishing_or_for_another_student(client):
    sid = start(client)["session_id"]
    other = start(client, student="stu-2")
    assert other["resumed"] is False and other["session_id"] != sid
    client.post(f"/sessions/{sid}/end")
    again = start(client)
    assert again["resumed"] is False and again["session_id"] != sid


def test_only_redacted_text_is_stored(client, monkeypatch):
    monkeypatch.setattr(service, "redact", lambda text: RedactedText("<REDACTED>", "ok"))
    sid = start(client)["session_id"]
    client.post(f"/sessions/{sid}/answers", json={"text": "my name is Jordan Lee"})
    stored = client.app.state.repository.get(sid).model_dump_json()
    assert "Jordan" not in stored and "<REDACTED>" in stored


def test_student_id_not_echoed_in_session_view(client):
    sid = start(client, student="secret-student-id")["session_id"]
    assert "secret-student-id" not in client.get(f"/sessions/{sid}").text


def test_cors_allows_only_configured_origin(make_client):
    client = make_client(frontend_origin="https://front.example")
    allowed = client.get("/sessions/nope", headers={"Origin": "https://front.example"})
    other = client.get("/sessions/nope", headers={"Origin": "https://other.example"})
    assert allowed.headers["access-control-allow-origin"] == "https://front.example"
    assert "access-control-allow-origin" not in other.headers


def test_session_view_shows_llm_cost(client):
    sid = start(client)["session_id"]
    assert client.get(f"/sessions/{sid}").json()["cost_usd"] == 0
    repository = client.app.state.repository
    session = repository.get(sid)
    session.llm_calls.append(
        LLMCall(
            purpose="analyze",
            model="gpt-6-luna",
            input_tokens=2000,
            output_tokens=500,
            cost_usd=0.00045,
            at=session.started_at,
        )
    )
    repository.save(session)
    view = client.get(f"/sessions/{sid}").json()
    assert view["llm_calls"] == 1 and view["cost_usd"] == 0.00045
