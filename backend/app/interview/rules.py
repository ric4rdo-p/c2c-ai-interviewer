"""Answer analysis and follow-up rules. Plug-in points owned by those tasks."""

from dataclasses import dataclass
from typing import Literal

from app.core.settings import Settings
from app.interview.questions import Bank, pick_question
from app.storage.records import Session


@dataclass(frozen=True)
class NextMove:
    kind: Literal["question", "follow_up", "end"]
    text: str | None = None
    question_id: str | None = None


def can_follow_up(session: Session, settings: Settings) -> bool:
    """The demo has one optional follow-up per main question."""
    return (
        session.turn_count < settings.max_turns
        and settings.max_follow_ups > 0
        and follow_ups_so_far(session) == 0
    )


def next_move(session: Session, wording: str | None, bank: Bank, settings: Settings) -> NextMove:
    if session.turn_count >= settings.max_turns:
        return NextMove("end")
    if wording and can_follow_up(session, settings):
        return NextMove("follow_up", wording)
    question = pick_question(session, bank, settings)
    if question is None:
        return NextMove("end")
    return NextMove(
        "question", " ".join(filter(None, (question.transition, question.text))), question.id
    )


def follow_ups_so_far(session: Session) -> int:
    """Follow-ups already asked for the current question."""
    count = 0
    for turn in reversed(session.turns):
        if turn.kind == "question":
            break
        count += 1
    return count
