"""Runs an interview: starting, answering, ending, expiring and returning feedback."""

import logging
import uuid
from collections.abc import Callable
from datetime import datetime

from app.core.settings import Settings
from app.feedback.quote_check import verify_quotes
from app.feedback.scoring import score
from app.interview.cost import Prices, record_llm_call, session_cost
from app.interview.questions import Bank, pick_question
from app.interview.rules import analyze_answer, next_move
from app.interview.state import transition
from app.privacy.redaction import redact
from app.providers.llm import LLMResult
from app.storage.records import LLMCall, Session, State, Track, Turn
from app.storage.repository import SessionRepository

log = logging.getLogger("ai_interviewer")


class SessionNotFound(Exception):
    pass


class ActionNotAllowed(Exception):
    """The request does not fit the session's current state."""


class NoQuestions(Exception):
    pass


class InterviewService:
    def __init__(
        self,
        repository: SessionRepository,
        bank: Bank,
        prices: Prices,
        settings: Settings,
        clock: Callable[[], datetime],
    ):
        self._repository = repository
        self._bank = bank
        self._prices = prices
        self._settings = settings
        self._now = clock

    def start(self, student_id: str, track: Track) -> Session:
        now = self._now()
        session = Session(
            session_id=uuid.uuid4().hex,
            student_id=student_id,
            track=track,
            state=State.CREATED,
            started_at=now,
            updated_at=now,
        )
        question = pick_question(session, self._bank, self._settings)
        if question is None:
            raise NoQuestions("no questions available")
        session.turns.append(
            Turn(kind="question", question_id=question.id, text=question.text, asked_at=now)
        )
        self._move(session, State.IN_PROGRESS)
        self._repository.create(session)
        return session

    def get(self, session_id: str) -> Session:
        """Load a session, expiring it first if it has been idle too long."""
        session = self._repository.get(session_id)
        if session is None:
            raise SessionNotFound("session not found")
        idle_s = (self._now() - session.updated_at).total_seconds()
        if session.state == State.IN_PROGRESS and idle_s > self._settings.idle_timeout_s:
            self._move(session, State.EXPIRED)
            self._save(session)
        return session

    def answer(self, session_id: str, text: str) -> Session:
        session = self.get(session_id)
        if session.state != State.IN_PROGRESS:
            raise ActionNotAllowed(f"session is {session.state.value}, not in_progress")
        turn = session.open_turn()
        if turn is None:
            raise ActionNotAllowed("no question is waiting for an answer")

        redacted = redact(text)  # only redacted text is stored or analyzed from here on
        now = self._now()
        turn.answer, turn.answered_at = redacted.text, now
        session.turn_count += 1

        move = next_move(session, analyze_answer(redacted, turn), self._bank, self._settings)
        if move.kind == "end":
            self._move(session, State.AWAITING_FEEDBACK)
        else:
            session.turns.append(
                Turn(kind=move.kind, question_id=move.question_id, text=move.text, asked_at=now)
            )
        self._save(session)
        return session

    def end(self, session_id: str) -> Session:
        session = self.get(session_id)
        self._move(session, State.AWAITING_FEEDBACK)
        self._save(session)
        return session

    def feedback(self, session_id: str) -> Session:
        session = self.get(session_id)
        if session.state == State.AWAITING_FEEDBACK:
            session.feedback = verify_quotes(score(session), session)
            self._move(session, State.COMPLETE)
            self._save(session)
        if session.state != State.COMPLETE:
            raise ActionNotAllowed(f"feedback not ready: session is {session.state.value}")
        return session

    def record_llm_call(self, session: Session, result: LLMResult, purpose: str) -> LLMCall:
        """Call after every LLM call made for this session, so its cost is counted."""
        return record_llm_call(
            session, result, purpose=purpose, at=self._now(), prices=self._prices
        )

    def _move(self, session: Session, new: State) -> None:
        """Change state through the state machine. Logs ids and states only, never text."""
        old = session.state
        session.state = transition(old, new)
        log.info("session %s: %s -> %s", session.session_id, old.value, new.value)
        if new in (State.COMPLETE, State.EXPIRED):
            log.info(
                "session %s cost: %d llm calls, $%.6f",
                session.session_id,
                len(session.llm_calls),
                session_cost(session),
            )

    def _save(self, session: Session) -> None:
        session.updated_at = self._now()
        self._repository.save(session)
