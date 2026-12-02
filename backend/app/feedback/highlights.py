"""Select a few coaching points from the answers already scored during the interview."""

from collections import defaultdict

from pydantic import BaseModel

from app.storage.records import Session


class Highlight(BaseModel):
    text: str
    turn_index: int
    quote: str | None = None


def highlights(session: Session) -> tuple[list[Highlight], list[Highlight]]:
    feedback = session.feedback
    if feedback is None:
        return [], []
    main_questions = {}
    question = 0
    for index, turn in enumerate(session.turns):
        if turn.kind == "question":
            question += 1
        if turn.answer is not None:
            main_questions[index] = question

    total = len(set(main_questions.values()))
    strengths: dict[str, dict[int, str]] = defaultdict(dict)

    def add_strength(name: str, index: int, quote: str) -> None:
        if index in main_questions:
            turn = session.turns[index]
            if turn.kind == "question" and quote and quote in (turn.answer or ""):
                strengths[name][index] = quote

    # Earlier interviews only retained evidence for the highest observed level.
    for dimension in feedback.dimensions:
        if dimension.level in ("solid", "strong"):
            for evidence in dimension.evidence:
                add_strength(dimension.dimension, evidence.turn_index, evidence.quote)
    for item in feedback.coaching:
        for name, quote in item.strengths.items():
            add_strength(name, item.turn_index, quote)

    glows = []
    for name, examples in sorted(strengths.items(), key=lambda pair: -len(pair[1])):
        count = len(examples)
        if count >= 3 and count * 5 >= total * 4:
            index = min(examples)
            skill = name.replace("_", " ")
            glows.append(
                Highlight(
                    text=f"{skill.capitalize()} was a strength in {count} of {total} questions.",
                    turn_index=index,
                    quote=examples[index],
                )
            )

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
    return glows[:2], grows[:2]
