import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from httpx2 import Client, MockTransport, Response

from answer_evaluation import RubricAssessment, create_luna_client
from app.core.settings import Settings
from app.interview.plan import DEMO_PLAN, InterviewPlan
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
    values = {
        "database_url": "sqlite://",
        "access_codes": CODES,
        "openai_api_key": "fixture-key",
    } | overrides
    return Settings(_env_file=None, **values)


def log_in(client: TestClient, user_id: str = STUDENT, code: str = "code-1", password=PASSWORD):
    return client.post(
        "/auth/login", json={"access_code": code, "user_id": user_id, "password": password}
    )


@pytest.fixture
def make_client(clock, monkeypatch):
    def respond(request):
        body = json.loads(request.content)
        assert request.url.path == "/v1/responses"
        assert body["store"] is False and body["text"]["format"]["strict"] is True
        assert body["model"] == "gpt-6-luna"
        payload = json.loads(body["input"])
        if "answers" in payload:
            output = {
                "turns": [
                    {
                        "turn_index": a["turn_index"],
                        "grades": [
                            {
                                "dimension": "communication",
                                "score": 3,
                                "evidence": a["answer"],
                                "rationale": "You explained the action. Add the outcome.",
                            }
                        ],
                        "grow": "Explain what changed after the test.",
                    }
                    for a in payload["answers"]
                ]
            }
        elif "action" in payload:
            output = {"question": "How did you check your result?"}
        else:
            quote = payload["answer"].split()[0]
            rubric = {
                n: {"assessment": None, "rationale": "Insufficient detail."}
                for n in RubricAssessment.model_fields
            }
            rubric["communication"] = {
                "assessment": {"score": 3, "evidence": quote},
                "rationale": "Clear response.",
            }
            star = None
            if payload["star_applicable"]:
                star = {
                    n: {"text": None, "weak": True, "feedback": "Missing detail."}
                    for n in ("situation", "task", "action", "result")
                }
                star.update(
                    personal_action=False,
                    outcome_or_learning=False,
                    score=1,
                    feedback="Describe a specific example.",
                )
            output = dict(
                star=star,
                rubric=rubric,
                expected_elements_addressed=[],
                expected_elements_missing=[],
                off_topic=False,
                vague=False,
                answer_quality_reason="Needs detail.",
                quotes=[quote],
                glow=None,
                grow="Add a result.",
                material_gap={"target": "result", "reason": "Missing."},
                specificity_gap=None,
                probe=None,
            )
        if body["text"]["format"]["name"] == "_LiveAnswer":
            signals = {
                k: output.pop(k)
                for k in (
                    "off_topic",
                    "vague",
                    "answer_quality_reason",
                    "material_gap",
                    "specificity_gap",
                    "probe",
                )
            }
            if payload["answer"] == "I tested the inputs.":
                signals.update(
                    material_gap=None,
                    probe={
                        "target": "test design",
                        "reason": "Interesting detail.",
                        "evidence": "tested",
                    },
                )
            output = {
                "signals": signals,
                "question": "How did you check your result?",
                "assessment": output,
            }
        result = {
            "id": "resp-test",
            "object": "response",
            "status": "completed",
            "model": body["model"],
            "output": [
                {
                    "id": "msg-test",
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {"type": "output_text", "text": json.dumps(output), "annotations": []}
                    ],
                }
            ],
            "usage": {"input_tokens": 100, "output_tokens": 30, "total_tokens": 130},
        }
        if body.get("stream"):
            serialized = json.dumps(output)
            events = [
                {"type": "response.output_text.delta", "delta": serialized[i : i + 11]}
                for i in range(0, len(serialized), 11)
            ]
            events.append({"type": "response.completed", "response": result})
            return Response(
                200,
                headers={"content-type": "text/event-stream"},
                text="".join("data: " + json.dumps(e) + "\n\n" for e in events),
            )
        return Response(200, json=result)

    def fake_client(*, config):
        return create_luna_client(
            config={**config, "OPENAI_API_KEY": "fixture-key"},
            http_client=Client(transport=MockTransport(respond)),
        )

    monkeypatch.setattr("app.providers.hosted.create_luna_client", fake_client)

    def _make(logged_in: bool = True, plan: InterviewPlan = DEMO_PLAN, **overrides) -> TestClient:
        app = create_app(fake_settings(**overrides), clock=clock, plan=plan)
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
