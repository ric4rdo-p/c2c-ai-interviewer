import json
from pathlib import Path

import pytest
from httpx2 import MockTransport, Request, Response
from openai import DefaultHttpxClient

from answer_evaluation import RubricAssessment

pytest.importorskip("streamlit")
redaction = pytest.importorskip("app.privacy.redaction")
AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
DEMO = Path(__file__).resolve().parents[1] / "answer_evaluation_demo.py"


def test_demo_redacts_input_and_displays_follow_up(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("en_core_web_lg")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")
    calls: list[str] = []
    email = "demo-student@example.test"
    evaluation = {
        "star": None,
        "rubric": {
            name: {"score": None, "evidence": None, "rationale": "Insufficient evidence."}
            for name in RubricAssessment.model_fields
        },
        "expected_elements_addressed": [],
        "expected_elements_missing": [],
        "off_topic": False,
        "vague": False,
        "answer_quality_reason": "Describes a debugging step.",
        "quotes": ["I found the failing case"],
        "glow": "You identified the bug.",
        "grow": "Explain the fix.",
        "material_gap": {"target": "the fix", "reason": "The answer ends at diagnosis."},
        "specificity_gap": None,
        "probe": None,
    }

    def respond(request: Request) -> Response:
        assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer fake-groq-key"
        assert email.encode() not in request.content
        body = json.loads(request.content)
        assert body["model"] == "openai/gpt-oss-20b"
        assert "<EMAIL>" in json.loads(body["messages"][1]["content"])["answer"]
        schema = body["response_format"]["json_schema"]["name"]
        calls.append(schema)
        content = (
            evaluation if schema == "AnswerEvaluation" else {"question": "How did you fix it?"}
        )
        return Response(
            200,
            json={
                "id": "mock-completion",
                "object": "chat.completion",
                "created": 1,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": json.dumps(content)},
                    }
                ],
            },
        )

    def mock_client(**options: object) -> DefaultHttpxClient:
        return DefaultHttpxClient(transport=MockTransport(respond), **options)

    monkeypatch.setattr("openai.DefaultHttpxClient", mock_client)
    app = AppTest.from_file(str(DEMO), default_timeout=60).run()
    assert [widget.label for widget in app.text_input] == ["Interview question"]
    app.selectbox[0].set_value("technical")
    app.text_area[0].set_value(f"I found the failing case and emailed {email}.")
    app.text_area[1].set_value("")
    app.button[0].click().run()

    assert not app.exception
    assert not app.error
    assert calls == ["AnswerEvaluation", "_FollowUpQuestion"]
    assert any(element.value == "How did you fix it?" for element in app.text)
    assert any("Follow-up wording" in element.label for element in app.expander)
    assert all(email not in element.value for element in app.json)
    assert all("fake-groq-key" not in element.value for element in app.json)


def test_demo_requires_key_in_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "  ")

    def unexpected_redaction(*_args: object, **_kwargs: object) -> None:
        pytest.fail("The demo began processing without a Groq key.")

    monkeypatch.setattr(redaction, "redact", unexpected_redaction)
    app = AppTest.from_file(str(DEMO)).run()
    app.button[0].click().run()

    assert not app.exception
    assert "Set GROQ_API_KEY in the environment" in app.error[0].value


def test_demo_blocks_requests_when_redaction_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")
    monkeypatch.setattr(
        redaction, "redact", lambda *_args, **_kwargs: redaction.RedactedText("", "uncertain")
    )

    def unexpected_client(**_kwargs: object) -> None:
        pytest.fail("The demo created a provider client after redaction failed.")

    monkeypatch.setattr("answer_evaluation.create_groq_client", unexpected_client)
    app = AppTest.from_file(str(DEMO)).run()
    app.button[0].click().run()
    assert not app.exception
    assert "Local redaction failed" in app.error[0].value
