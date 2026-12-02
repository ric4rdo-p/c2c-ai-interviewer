"""Select a few coaching points from the answers already scored during the interview."""

from collections.abc import Iterator

from pydantic import BaseModel

from app.storage.records import Feedback, Session


class Highlight(BaseModel):
    text: str
    turn_index: int
    quote: str | None = None


def highlights(session: Session) -> tuple[list[Highlight], list[Highlight]]:
    feedback = session.feedback or Feedback(dimensions=[])
    main_questions = {}
    question = 0
    for index, turn in enumerate(session.turns):
        if turn.kind == "question":
            question += 1
        if turn.answer and turn.answer.strip():
            main_questions[index] = question

    glows = _answer_glows(session, feedback, main_questions)

    # Use the latest coaching for each question so its follow-up can refine the advice.
    latest = {
        main_questions[item.turn_index]: item
        for item in feedback.coaching
        if item.turn_index in main_questions
    }
    grows = []
    seen = set()
    for item in sorted(latest.values(), key=lambda item: not item.has_gap):
        key = " ".join(item.grow.casefold().split()).rstrip(".!")
        if key and key not in seen:
            grows.append(Highlight(text=item.grow, turn_index=item.turn_index))
            seen.add(key)
    return glows, grows[:2]


def _glow_candidates(feedback: Feedback) -> Iterator[Highlight]:
    for item in feedback.coaching:
        if item.glow and item.glow_quote:
            yield Highlight(text=item.glow, turn_index=item.turn_index, quote=item.glow_quote)

    # Earlier interviews and recovered scores can have rubric evidence without written praise.
    for dimension in feedback.dimensions:
        if dimension.level in ("solid", "strong"):
            for evidence in dimension.evidence:
                yield _skill_glow(dimension.dimension, evidence.turn_index, evidence.quote)
    for item in feedback.coaching:
        for skill, quote in item.strengths.items():
            yield _skill_glow(skill, item.turn_index, quote)


def _skill_glow(skill: str, index: int, quote: str) -> Highlight:
    return Highlight(
        text=f"You showed {skill.replace('_', ' ')} in this answer.", turn_index=index, quote=quote
    )


def _answer_glows(
    session: Session, feedback: Feedback, main_questions: dict[int, int]
) -> list[Highlight]:
    glows: list[Highlight] = []
    used_questions: set[int] = set()
    for candidate in _glow_candidates(feedback):
        number = main_questions.get(candidate.turn_index)
        if (
            number is None
            or number in used_questions
            or any(g.text == candidate.text for g in glows)
        ):
            continue
        answer = session.turns[candidate.turn_index].answer
        if candidate.quote and candidate.quote.strip() and candidate.quote in answer:
            glows.append(candidate)
            used_questions.add(number)
            if len(glows) == 2:
                break

    if not glows and main_questions:
        count = len(set(main_questions.values()))
        practice = (
            "You took the first step by answering an interview question."
            if count == 1
            else f"You practiced answering {count} different interview questions."
        )
        glows.append(Highlight(text=practice, turn_index=next(iter(main_questions))))
    return glows
