"""Rubric scoring. Plug-in point owned by the rubric task."""

from app.storage.records import DimensionScore, Evidence, Feedback, Session


def score(session: Session) -> Feedback:
    """STUB: fixed example feedback quoting the first answer."""
    answered = [(i, t.answer) for i, t in enumerate(session.turns) if t.answer]
    evidence = [Evidence(quote=answered[0][1][:80], turn_index=answered[0][0])] if answered else []
    return Feedback(
        dimensions=[
            DimensionScore(dimension="answer_structure", level="solid", evidence=evidence),
            DimensionScore(dimension="communication_clarity", level="solid", evidence=evidence),
        ],
        note="Placeholder feedback from the skeleton. Real rubric scoring is not plugged in yet.",
    )
