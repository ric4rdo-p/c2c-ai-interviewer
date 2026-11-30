"""Every quote in feedback must appear word for word in the transcript."""

from app.storage.records import Evidence, Feedback, Session


def verify_quotes(feedback: Feedback, session: Session) -> Feedback:
    """Return the feedback with any quote that is not in its cited answer removed."""
    dimensions = [
        d.model_copy(update={"evidence": [e for e in d.evidence if _is_verbatim(e, session)]})
        for d in feedback.dimensions
    ]
    return feedback.model_copy(update={"dimensions": dimensions})


def _is_verbatim(evidence: Evidence, session: Session) -> bool:
    if not evidence.quote or not 0 <= evidence.turn_index < len(session.turns):
        return False
    return evidence.quote in (session.turns[evidence.turn_index].answer or "")
