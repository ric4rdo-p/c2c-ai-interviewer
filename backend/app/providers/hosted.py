"""Hosted answer evaluation behind the API's local PII gate."""

from collections.abc import Callable

from answer_evaluation import (
    AnswerEvaluation,
    EvaluationError,
    LunaClient,
    RecoveredTurn,
    create_luna_client,
    evaluate_answer,
    evaluate_live_answer,
    recover_scores,
)
from app.core.settings import Settings
from app.privacy.redaction import RedactedText, redact
from app.providers.llm import LLMResult
from app.storage.records import Turn


def interview_client(settings: Settings, record: Callable[[LLMResult, str], object]) -> LunaClient:
    config = {"LLM_MODEL": settings.llm_model}
    if settings.openai_api_key:
        config["OPENAI_API_KEY"] = settings.openai_api_key.get_secret_value()
    client = create_luna_client(config=config)
    client.on_usage = lambda model, inputs, outputs, purpose: record(
        LLMResult("", model, inputs, outputs), purpose
    )
    return client


def recover_missed(
    settings: Settings, turns: list[tuple[int, Turn]], record: Callable[[LLMResult, str], object]
) -> list[RecoveredTurn]:
    answers = []
    for index, turn in turns:
        question = redact(turn.text, kind="answer")
        answer = redact(turn.answer or "", kind="answer")
        if question.status == "ok" and answer.status == "ok" and answer.text.strip():
            answers.append({"turn_index": index, "question": question.text, "answer": answer.text})
    if not answers:
        return []
    with interview_client(settings, record) as client:
        return recover_scores(client, answers)


def assess(
    answer: RedactedText,
    question: str,
    category: str,
    prior_exchange: str,
    follow_ups: int,
    turns: int,
    settings: Settings,
    record: Callable[[LLMResult, str], object],
    *,
    story_question: bool,
    allow_follow_up: bool,
    next_prompt: str = "",
    preview: Callable[[str], None] | None = None,
) -> tuple[AnswerEvaluation | None, str | None]:
    safe_question = redact(question, kind="answer")
    context = redact(prior_exchange, kind="answer")
    if not isinstance(answer, RedactedText) or any(
        value.status != "ok" for value in (answer, safe_question, context)
    ):
        raise EvaluationError("api", "Interview text could not be redacted.")
    with interview_client(settings, record) as client:
        client.on_question_preview = preview
        question_type = "technical" if category == "technical" else "behavioral"
        if allow_follow_up:
            return evaluate_live_answer(
                client,
                safe_question.text,
                answer.text,
                question_type,
                context.text,
                story_question and question_type == "behavioral",
                follow_ups,
                turns,
                next_prompt,
            )
        evaluation = evaluate_answer(
            safe_question.text,
            answer.text,
            question_type,
            context=context.text,
            star_applicable=story_question,
            client=client,
        )
        return evaluation, None
