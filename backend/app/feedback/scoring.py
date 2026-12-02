"""Build session feedback from verified, per-answer rubric evidence."""

import re

from answer_evaluation import AnswerEvaluation
from app.storage.records import AnswerCoaching, DimensionScore, Evidence, Feedback, Session

_LEVELS = ("developing", "developing", "solid", "strong")


def include_evaluation(session: Session, evaluation: AnswerEvaluation) -> Feedback:
    return include_scores(
        session,
        len(session.turns) - 1,
        [
            (name, grade.score, grade.evidence, grade.rationale)
            for name, grade in evaluation.rubric
            if grade.score is not None and grade.evidence
        ],
        evaluation.grow,
        evaluation.glow,
        bool(evaluation.off_topic or evaluation.material_gap or evaluation.specificity_gap),
        glow_quote=next(iter(evaluation.quotes), None),
    )


def coaching_note(note: str) -> str:
    """Remove operational notes left in older sessions from the student-facing report."""
    if note == "No scored answer evidence is available.":
        return ""
    return "\n".join(
        line
        for line in note.splitlines()
        if not re.fullmatch(r"Turn \d+: Scoring was unavailable for this answer\.", line)
    )


def include_scores(
    session: Session,
    index: int,
    grades: list[tuple[str, int, str, str]],
    grow: str,
    glow: str | None,
    has_gap: bool,
    *,
    glow_quote: str | None = None,
) -> Feedback:
    previous = score(session)
    dimensions = {dimension.dimension: dimension for dimension in previous.dimensions}
    grades = [
        (name, value, quote, rationale)
        for name, value, quote, rationale in grades
        if quote and quote in (session.turns[index].answer or "")
    ]
    for name, value, quote, rationale in grades:
        level = _LEVELS[value - 1]
        best = dimensions.get(name)
        evidence = Evidence(quote=quote, turn_index=index, rationale=rationale)
        if best is None or _LEVELS.index(level) > _LEVELS.index(best.level):
            dimensions[name] = DimensionScore(dimension=name, level=level, evidence=[evidence])
        elif best.level == level:
            dimensions[name] = best.model_copy(update={"evidence": [*best.evidence, evidence]})
    note = " ".join(filter(None, (glow, grow)))
    notes = [previous.note] if session.feedback and previous.note else []
    if note:
        notes.append(f"Turn {index + 1}: {note}")
    coaching = AnswerCoaching(
        turn_index=index,
        glow=glow,
        glow_quote=glow_quote
        if glow and glow_quote and glow_quote in (session.turns[index].answer or "")
        else None,
        strengths={name: quote for name, value, quote, _ in grades if value >= 3},
        grow=grow,
        has_gap=has_gap,
    )
    return Feedback(
        dimensions=list(dimensions.values()),
        note="\n".join(notes),
        coaching=sorted([*previous.coaching, coaching], key=lambda item: item.turn_index),
        pending_scores=[i for i in previous.pending_scores if i != index],
    )


def score(session: Session) -> Feedback:
    return session.feedback or Feedback(
        dimensions=[], note="No scored answer evidence is available."
    )
