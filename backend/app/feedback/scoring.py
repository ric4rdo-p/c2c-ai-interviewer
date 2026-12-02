"""Build session feedback from verified, per-answer rubric evidence."""

from answer_evaluation import AnswerEvaluation
from app.storage.records import AnswerCoaching, DimensionScore, Evidence, Feedback, Session

_LEVELS = ("developing", "developing", "solid", "strong")


def include_evaluation(session: Session, evaluation: AnswerEvaluation) -> Feedback:
    previous = score(session)
    dimensions = {dimension.dimension: dimension for dimension in previous.dimensions}
    for name, grade in evaluation.rubric:
        if grade.score is None or grade.evidence is None:
            continue
        level = _LEVELS[grade.score - 1]
        best = dimensions.get(name)
        evidence = Evidence(quote=grade.evidence, turn_index=len(session.turns) - 1)
        if best is None or _LEVELS.index(level) > _LEVELS.index(best.level):
            dimensions[name] = DimensionScore(dimension=name, level=level, evidence=[evidence])
        elif best.level == level:
            dimensions[name] = best.model_copy(update={"evidence": [*best.evidence, evidence]})
    note = " ".join(filter(None, (evaluation.glow, evaluation.grow)))
    notes = [previous.note] if session.feedback and previous.note else []
    if note:
        notes.append(f"Turn {session.turn_count}: {note}")
    coaching = AnswerCoaching(
        turn_index=len(session.turns) - 1,
        strengths={
            name: grade.evidence
            for name, grade in evaluation.rubric
            if grade.score is not None and grade.score >= 3 and grade.evidence
        },
        grow=evaluation.grow,
        has_gap=bool(evaluation.off_topic or evaluation.material_gap or evaluation.specificity_gap),
    )
    return Feedback(
        dimensions=list(dimensions.values()),
        note="\n".join(notes),
        coaching=[*previous.coaching, coaching],
    )


def score(session: Session) -> Feedback:
    return session.feedback or Feedback(
        dimensions=[], note="No scored answer evidence is available."
    )
