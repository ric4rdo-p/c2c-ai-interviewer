"""Runs an interview: starting or resuming, answering, ending and producing feedback.

Every method takes the student ID from the caller's access code. A student can only see or
change their own sessions; anyone else's look like they don't exist.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta

from answer_evaluation import EvaluationError
from app.core.settings import Settings
from app.feedback.quote_check import verify_quotes
from app.feedback.scoring import include_evaluation, score
from app.interview.cost import Prices, check_priced, record_llm_call, session_cost
from app.interview.questions import Bank, pick_question
from app.interview.rules import follow_ups_so_far, next_move
from app.interview.state import transition
from app.privacy.redaction import redact
from app.providers.hosted import assess
from app.providers.llm import LLMResult
from app.storage.records import LLMCall, Session, State, Turn
from app.storage.repository import AlreadyOpen, SessionRepository

log = logging.getLogger("ai_interviewer")


class SessionNotFound(Exception):
    pass


class ActionNotAllowed(Exception):
    """The request does not fit the session's current state."""


class NoQuestions(Exception):
    pass


class AnswerNotProcessed(Exception):
    """Redaction failed, so the answer was not stored. The student can submit it again."""


class InterviewService:
    def __init__(
        self,
        repository: SessionRepository,
        bank: Bank,
        prices: Prices,
        settings: Settings,
        clock: Callable[[], datetime],
    ):
        check_priced(settings.llm_model, prices)  # fail at startup, not after a paid call
        if settings.gemini_api_key:
            check_priced(settings.gemini_model, prices)
        if settings.hf_token:
            check_priced(settings.hf_model, prices)
        self._repository = repository
        self._bank = bank
        self._prices = prices
        self._settings = settings
        self._now = clock

    def start(self, student_id: str) -> tuple[Session, bool]:
        """Start an interview, or return the student's unfinished one so they pick up where
        they left off. The bool is True when an existing session was resumed."""
        unfinished = self._repository.unfinished_session(student_id)
        if unfinished is not None:
            log.info("session %s resumed", unfinished.session_id)
            return unfinished, True
        now = self._now()
        session = Session(
            session_id=uuid.uuid4().hex,
            student_id=student_id,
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
        try:
            self._repository.create(session)
        except AlreadyOpen:
            # Another request started one for this student at the same moment. Use that one.
            existing = self._repository.unfinished_session(student_id)
            if existing is None:
                raise
            return existing, True
        return session, False

    def get(self, session_id: str, student_id: str) -> Session:
        """Load one of the student's sessions. Sessions never time out."""
        session = self._repository.get(session_id)
        if session is None or session.student_id != student_id:
            raise SessionNotFound("session not found")
        return session

    def answer(self, session_id: str, student_id: str, text: str) -> Session:
        session = self.get(session_id, student_id)
        if session.state != State.IN_PROGRESS:
            raise ActionNotAllowed(f"session is {session.state.value}, not in_progress")
        turn = session.open_turn()
        if turn is None:
            raise ActionNotAllowed("no question is waiting for an answer")

        redacted = redact(
            text, kind="answer"
        )  # only redacted text is stored or analyzed from here on
        if redacted.status != "ok":
            raise AnswerNotProcessed("your answer could not be processed; please send it again")
        now = self._now()
        turn.answer, turn.answered_at = redacted.text, now
        session.turn_count += 1

        root = next(t for t in reversed(session.turns) if t.kind == "question")
        category = next(
            (
                category
                for category, questions in self._bank.items()
                if any(q.id == root.question_id for q in questions)
            ),
            "behavioral",
        )
        count = follow_ups_so_far(session)
        try:
            evaluation, wording = assess(
                redacted,
                turn.text,
                category,
                root.text,
                count,
                session.turn_count,
                self._settings,
                lambda result, purpose: self.record_llm_call(session, result, purpose),
            )
        except EvaluationError as error:
            raise AnswerNotProcessed("Evaluation unavailable. Please retry this answer.") from error
        session.feedback = include_evaluation(session, evaluation)
        move = next_move(session, wording, self._bank, self._settings)
        if move.kind == "end":
            self._move(session, State.AWAITING_FEEDBACK)
        else:
            session.turns.append(
                Turn(kind=move.kind, question_id=move.question_id, text=move.text, asked_at=now)
            )
        self._save(session)  # refused if another answer to the same turn was saved first
        return session

    def end(self, session_id: str, student_id: str) -> Session:
        session = self.get(session_id, student_id)
        self._move(session, State.AWAITING_FEEDBACK)
        self._save(session)
        return session

    def generate_feedback(self, session_id: str, student_id: str) -> Session:
        """Score the interview once. The session is claimed (moved to scoring and saved) before
        scoring starts, so a second request at the same time is refused instead of paying for
        a second round of LLM calls. Calling it again after it finished just returns the result.
        """
        session = self.get(session_id, student_id)
        if session.state == State.COMPLETE:
            return session
        if session.state == State.SCORING and self._claim_abandoned(session):
            self._move(session, State.AWAITING_FEEDBACK)
        if session.state == State.SCORING:
            raise ActionNotAllowed("feedback is already being generated; try again shortly")
        if session.state != State.AWAITING_FEEDBACK:
            raise ActionNotAllowed(f"feedback not ready: session is {session.state.value}")

        self._move(session, State.SCORING)
        self._save(session)  # the claim: only one request gets past this line
        try:
            feedback = verify_quotes(score(session), session)
        except Exception:
            self._move(session, State.AWAITING_FEEDBACK)  # release the claim so it can be retried
            self._save(session)
            raise
        session.feedback = feedback
        self._move(session, State.COMPLETE)
        self._save(session)
        return session

    def feedback(self, session_id: str, student_id: str) -> Session:
        """Read feedback that was already generated. Changes nothing."""
        session = self.get(session_id, student_id)
        if session.state != State.COMPLETE:
            raise ActionNotAllowed(f"feedback not ready: session is {session.state.value}")
        return session

    def record_llm_call(self, session: Session, result: LLMResult, purpose: str) -> LLMCall:
        """Call after every LLM call made for this session, so its cost is counted."""
        return record_llm_call(
            session, result, purpose=purpose, at=self._now(), prices=self._prices
        )

    def _claim_abandoned(self, session: Session) -> bool:
        """A scoring claim this old means the server stopped mid-scoring."""
        timeout = timedelta(seconds=self._settings.scoring_timeout_s)
        return self._now() - session.updated_at > timeout

    def _move(self, session: Session, new: State) -> None:
        """Change state through the state machine. Logs ids and states only, never text."""
        old = session.state
        session.state = transition(old, new)
        log.info("session %s: %s -> %s", session.session_id, old.value, new.value)
        if new == State.COMPLETE:
            log.info(
                "session %s cost: %d llm calls, $%.6f",
                session.session_id,
                len(session.llm_calls),
                session_cost(session),
            )

    def _save(self, session: Session) -> None:
        session.updated_at = self._now()
        self._repository.save(session)
