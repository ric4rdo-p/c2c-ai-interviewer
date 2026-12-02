"""Hosted answer evaluation behind the API's local PII gate."""

from collections.abc import Callable

from answer_evaluation import (
    AnswerEvaluation,
    EvaluationError,
    create_hosted_client,
    evaluate_answer,
    generate_follow_up_question,
    select_follow_up,
)
from app.core.settings import Settings
from app.privacy.redaction import RedactedText, redact
from app.providers.llm import LLMResult


def assess(
    answer: RedactedText,
    question: str,
    category: str,
    original_question: str,
    follow_ups: int,
    turns: int,
    settings: Settings,
    record: Callable[[LLMResult, str], object],
) -> tuple[AnswerEvaluation, str | None]:
    safe_question = redact(question, kind="answer")
    context = redact(original_question if follow_ups else "", kind="answer")
    if not isinstance(answer, RedactedText) or any(
        value.status != "ok" for value in (answer, safe_question, context)
    ):
        raise EvaluationError("api", "Interview text could not be redacted.")
    config = {"GEMINI_MODEL": settings.gemini_model, "HF_MODEL": settings.hf_model}
    if settings.gemini_api_key:
        config["GEMINI_API_KEY"] = settings.gemini_api_key.get_secret_value()
    if settings.hf_token:
        config["HF_TOKEN"] = settings.hf_token.get_secret_value()
    with create_hosted_client(config=config) as client:

        def track(model: str, inputs: int, outputs: int, purpose: str) -> None:
            record(LLMResult("", model, inputs, outputs), purpose)

        client.on_usage = track
        evaluation = evaluate_answer(
            safe_question.text,
            answer.text,
            "technical" if category == "technical" else "behavioral",
            context=context.text,
            client=client,
        )
        if turns >= settings.max_turns or follow_ups >= settings.max_follow_ups:
            return evaluation, None
        decision = select_follow_up(
            evaluation, follow_ups_asked=follow_ups, interviewer_turns=turns
        )
        wording = generate_follow_up_question(
            decision, safe_question.text, answer.text, client=client, context=context.text
        )
        return evaluation, wording
