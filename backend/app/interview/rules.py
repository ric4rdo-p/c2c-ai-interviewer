"""Answer analysis and follow-up rules. Plug-in points owned by those tasks."""

from dataclasses import dataclass
from typing import Literal

from app.core.settings import Settings
from app.interview.questions import Bank, pick_question
from app.privacy.redaction import RedactedText
from app.storage.records import Session, Turn


@dataclass(frozen=True)
class Analysis:
    on_topic: bool
    completeness: Literal["weak", "partial", "strong"]
    notes: str


@dataclass(frozen=True)
class NextMove:
    kind: Literal["question", "follow_up", "end"]
    text: str | None = None
    question_id: str | None = None


def analyze_answer(answer: RedactedText, turn: Turn) -> Analysis:
    """STUB: fixed analysis. The real version calls the LLM provider."""
    return Analysis(on_topic=True, completeness="partial", notes="stub analysis")


def next_move(session: Session, analysis: Analysis, bank: Bank, settings: Settings) -> NextMove:
    """STUB rules: stop at the turn cap, follow up unless the answer was strong and the
    follow-up cap allows, otherwise move to the next planned question or end."""
    if session.turn_count >= settings.max_turns:
        return NextMove("end")
    if analysis.completeness != "strong" and _follow_ups_so_far(session) < settings.max_follow_ups:
        return NextMove("follow_up", "Can you tell me more about that? (placeholder follow-up)")
    question = pick_question(session, bank, settings)
    if question is None:
        return NextMove("end")
    return NextMove("question", question.text, question.id)


def _follow_ups_so_far(session: Session) -> int:
    """Follow-ups already asked for the current question."""
    count = 0
    for turn in reversed(session.turns):
        if turn.kind == "question":
            break
        count += 1
    return count
