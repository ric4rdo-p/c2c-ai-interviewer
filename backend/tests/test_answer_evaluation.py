import json
from unittest.mock import Mock

import pytest
from httpx2 import Client, MockTransport, Request, Response
from openai import OpenAI, OpenAIError

from answer_evaluation import (
    AnswerEvaluation,
    EvaluationError,
    FollowUpDecision,
    RubricAssessment,
    create_groq_client,
    create_hosted_client,
    create_luna_client,
    evaluate_answer,
    generate_follow_up_question,
    select_follow_up,
)

QUESTION = "Tell me how you debugged a program."
ANSWER = "I logged the inputs to find the failing case."


def completion(content: dict, *, finish_reason: str = "stop", refusal: str | None = None) -> Mock:
    return Mock(
        choices=[
            Mock(
                finish_reason=finish_reason,
                message=Mock(content=json.dumps(content), refusal=refusal),
            )
        ]
    )


def test_groq_evaluation_and_follow_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_MODEL", raising=False)
    client = Mock(spec=OpenAI)
    create = client.chat.completions.create
    evaluation_payload = {
        "star": None,
        "rubric": {
            name: {"assessment": None, "rationale": "Insufficient evidence."}
            for name in RubricAssessment.model_fields
        },
        "expected_elements_addressed": ["Reproduce the issue"],
        "expected_elements_missing": ["Explain the fix"],
        "off_topic": False,
        "vague": False,
        "answer_quality_reason": "Describes a debugging step.",
        "quotes": ["I logged the inputs"],
        "glow": "You described how you found the failing case.",
        "grow": "Describe how you fixed the bug.",
        "material_gap": {"target": "the fix", "reason": "The answer ends at diagnosis."},
        "specificity_gap": None,
        "probe": None,
    }
    evaluation_payload["rubric"]["problem_solving"] = {
        "assessment": {"score": 3, "evidence": "I logged the inputs"},
        "rationale": "Describes a specific debugging step.",
    }
    evaluation_payload["rubric"]["learning_ability"] = {
        "assessment": {"score": 4, "evidence": "I learned to write regression tests"},
        "rationale": "Demonstrates learning.",
    }
    create.side_effect = [
        completion({**evaluation_payload, "quotes": ["I added a test"]}),
        completion(evaluation_payload),
        completion({"question": "How did you fix the bug?"}),
    ]

    evaluation = evaluate_answer(
        QUESTION, ANSWER, "technical", ["Reproduce the issue", "Explain the fix"], client=client
    )
    decision = select_follow_up(evaluation, follow_ups_asked=0, interviewer_turns=1)
    follow_up = generate_follow_up_question(decision, QUESTION, ANSWER, client=client)

    assert evaluation.quotes == ["I logged the inputs"]
    assert evaluation.rubric.problem_solving.score == 3
    assert evaluation.rubric.problem_solving.evidence == "I logged the inputs"
    assert evaluation.rubric.learning_ability.score is None
    assert evaluation.rubric.learning_ability.evidence is None
    assert "could not be verified" in evaluation.rubric.learning_ability.rationale
    assert evaluation.rubric.collaboration.score is None
    assert evaluation.rubric.collaboration.evidence is None
    assert decision.action == "targeted"
    assert follow_up == "How did you fix the bug?"
    first, retry, wording = (call.kwargs for call in create.call_args_list)
    assert first["model"] == wording["model"] == "openai/gpt-oss-20b"
    assert first["response_format"]["json_schema"]["strict"] is True
    assert first["response_format"]["json_schema"]["name"] == "AnswerEvaluation"
    assert wording["response_format"]["json_schema"]["name"] == "_FollowUpQuestion"
    assert json.loads(first["messages"][1]["content"])["answer"] == ANSWER
    assert "Previous attempt failed validation" in retry["messages"][0]["content"]

    capped = select_follow_up(evaluation, follow_ups_asked=1, interviewer_turns=1)
    assert generate_follow_up_question(capped, QUESTION, ANSWER, client=client) is None
    assert create.call_count == 3


def test_rubric_schema_requires_score_and_evidence_together() -> None:
    definitions = AnswerEvaluation.model_json_schema()["$defs"]
    assert definitions["RubricAssessment"]["properties"]["collaboration"] == {
        "$ref": "#/$defs/_GroqRubricDimension"
    }
    dimension = definitions["_GroqRubricDimension"]
    assert set(dimension["required"]) == {"assessment", "rationale"}
    assert dimension["properties"]["assessment"]["anyOf"] == [
        {"$ref": "#/$defs/_RubricEvidence"},
        {"type": "null"},
    ]
    graded = definitions["_RubricEvidence"]
    assert set(graded["required"]) == {"score", "evidence"}
    assert graded["additionalProperties"] is False
    assert graded["properties"]["score"]["type"] == "integer"
    assert graded["properties"]["evidence"]["type"] == "string"


@pytest.mark.parametrize(
    ("result", "kind"),
    [
        (completion({}, finish_reason="length"), "incomplete"),
        (completion({}, finish_reason="content_filter"), "refusal"),
        (completion({}, refusal="Declined"), "refusal"),
        (OpenAIError("Provider details"), "api"),
    ],
)
def test_groq_completion_errors(result: Mock | OpenAIError, kind: str) -> None:
    client = Mock(spec=OpenAI)
    create = client.chat.completions.create
    create.side_effect = [result]
    decision = FollowUpDecision(action="targeted", target="the fix", reason="Missing detail.")

    with pytest.raises(EvaluationError) as failure:
        generate_follow_up_question(decision, QUESTION, ANSWER, client=client)

    assert failure.value.kind == kind
    assert create.call_count == 1


def test_groq_client_uses_groq_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "fake-openai-key")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(EvaluationError, match="GROQ_API_KEY"):
        create_groq_client()

    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")
    with create_groq_client() as client:
        assert str(client.base_url) == "https://api.groq.com/openai/v1/"
        assert client.api_key == "fake-groq-key"


@pytest.mark.parametrize("success", [True, False])
@pytest.mark.parametrize("hosted", [True, False])
def test_rate_limit_fallback_chain(
    monkeypatch: pytest.MonkeyPatch, success: bool, hosted: bool
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "test-groq")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    monkeypatch.setenv("HF_TOKEN", "test-hf")
    for variable in ("LLM_MODEL", "GEMINI_MODEL", "HF_MODEL"):
        monkeypatch.delenv(variable, raising=False)
    attempts = []

    def respond(request: Request) -> Response:
        body = json.loads(request.content)
        attempts.append((request.url.host, body["model"], request.headers["authorization"]))
        if request.url.host == "router.huggingface.co" and success:
            assert body["response_format"] == {"type": "json_object"}
            return Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": '{"question":"What did you test?"}',
                            },
                        }
                    ]
                },
            )
        return Response(429, json={"error": {"message": "Rate limited"}})

    factory = create_hosted_client if hosted else create_groq_client
    with factory(http_client=Client(transport=MockTransport(respond))) as client:
        decision = FollowUpDecision(action="targeted", target="testing", reason="Missing detail.")
        if success:
            assert (
                generate_follow_up_question(decision, QUESTION, ANSWER, client=client)
                == "What did you test?"
            )
        else:
            with pytest.raises(EvaluationError, match="All configured models are rate-limited"):
                generate_follow_up_question(decision, QUESTION, ANSWER, client=client)
    groq_attempts = [
        ("api.groq.com", "openai/gpt-oss-20b", "Bearer test-groq"),
        ("api.groq.com", "openai/gpt-oss-120b", "Bearer test-groq"),
    ]
    assert attempts == ([] if hosted else groq_attempts) + [
        ("generativelanguage.googleapis.com", "gemini-3.1-flash-lite", "Bearer test-gemini"),
        *(
            [("generativelanguage.googleapis.com", "gemini-3.5-flash-lite", "Bearer test-gemini")]
            if hosted
            else []
        ),
        ("router.huggingface.co", "Qwen/Qwen3-32B", "Bearer test-hf"),
    ]


def test_streamed_question_recovers_from_empty_primary_stream():
    attempts, previews = [], []

    def respond(request):
        assert json.loads(request.content)["stream"] is True
        attempts.append(request.url.host)
        chunks = []
        if len(attempts) == 2:
            for text, finish in [('{"question":"How', None), (' did you test it?"}', "stop")]:
                chunk = {
                    "id": "test",
                    "model": "fixture",
                    "object": "chat.completion.chunk",
                    "created": 0,
                    "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": finish}],
                }
                chunks.append("data: " + json.dumps(chunk))
        chunks.append("data: [DONE]")
        return Response(
            200,
            headers={"Content-Type": "text/event-stream"},
            text="\n\n".join(chunks) + "\n\n",
        )

    config = {"GEMINI_API_KEY": "test-key", "HF_TOKEN": "test-token"}
    with create_hosted_client(
        config=config, http_client=Client(transport=MockTransport(respond))
    ) as client:
        client.on_question_preview = previews.append
        decision = FollowUpDecision(action="targeted", target="testing", reason="Missing detail.")
        question = generate_follow_up_question(decision, QUESTION, ANSWER, client=client)
    assert len(attempts) == 2
    assert previews == ["How", "How did you test it?"]
    assert question == previews[-1]


def test_luna_uses_openai_key_and_luna_model(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    with create_luna_client() as client:
        assert client.api_key == "test-openai"
        assert str(client.base_url) == "https://api.openai.com/v1/"
        assert client.interview_model == "gpt-6-luna"
    monkeypatch.delenv("OPENAI_API_KEY")
    with pytest.raises(EvaluationError, match="OPENAI_API_KEY"):
        create_luna_client()


@pytest.mark.parametrize(
    "status,code",
    [
        (401, "invalid_api_key"),
        (403, "permission_denied"),
        (404, "model_not_found"),
        (429, "insufficient_quota"),
    ],
)
def test_luna_reports_configuration_failures_without_provider_details(status, code):
    def reject(_request):
        return Response(
            status, json={"error": {"code": code, "message": "private provider message"}}
        )

    with create_luna_client(
        config={"OPENAI_API_KEY": "fixture-key"},
        http_client=Client(transport=MockTransport(reject)),
    ) as client:
        with pytest.raises(EvaluationError) as failure:
            evaluate_answer(QUESTION, ANSWER, "technical", client=client)
    assert failure.value.kind == "configuration"
    assert "private provider message" not in str(failure.value)
