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
from app.feedback.scoring import include_evaluation, include_scores, score
from app.interview.cost import Prices, check_priced, record_llm_call, session_cost
from app.interview.plan import DEMO_PLAN, INTERVIEW_MODEL, InterviewPlan
from app.interview.questions import Bank, pick_question, resume_question
from app.interview.rules import can_follow_up, follow_ups_so_far, next_move
from app.interview.state import transition
from app.privacy.redaction import redact
from app.providers.hosted import assess, recover_missed
from app.providers.llm import LLMResult
from app.storage.records import Feedback, LLMCall, Session, State, Turn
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


class InterviewUnavailable(Exception):
    """The provider could not finish the requested interview operation."""


class InterviewService:
    def __init__(
        self,
        repository: SessionRepository,
        bank: Bank,
        prices: Prices,
        settings: Settings,
        clock: Callable[[], datetime],
        plan: InterviewPlan = DEMO_PLAN,
    ):
        check_priced(INTERVIEW_MODEL, prices)  # fail at startup, not after a paid call
        self._repository = repository
        self._bank = bank
        self._prices = prices
        self._settings = settings
        self._plan = plan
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
        question = pick_question(session, self._bank, self._plan)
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

    def resume_opener(
        self, session_id: str, student_id: str, topic: str | None, resume_text: str = ""
    ) -> Turn:
        session = self.get(session_id, student_id)
        turn = session.open_turn()
        if session.state != State.IN_PROGRESS or session.turn_count or turn is None:
            raise ActionNotAllowed("the opening question has already been answered")
        for question in self._bank.get("behavioral", []):
            if question.id == turn.question_id and question.resume_prompts:
                safe = redact(resume_text, kind="resume") if resume_text else None
                tailored = (
                    resume_question(safe.text, session_id, question.resume_prompts)
                    if safe and safe.status == "ok"
                    else None
                )
                turn.text = tailored or question.resume_prompts.get(topic, question.text)
                self._save(session)
                break
        return turn

    def get(self, session_id: str, student_id: str) -> Session:
        """Load one of the student's sessions. Sessions never time out."""
        session = self._repository.get(session_id)
        if session is None or session.student_id != student_id:
            raise SessionNotFound("session not found")
        return session

    def answer(
        self,
        session_id: str,
        student_id: str,
        text: str,
        *,
        expected_turn: int | None = None,
        preview: Callable[[str], None] | None = None,
    ) -> Session:
        session = self.get(session_id, student_id)
        if expected_turn is not None and session.turn_count != expected_turn:
            raise ActionNotAllowed("this interview already advanced")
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
        question = next(
            (q for questions in self._bank.values() for q in questions if q.id == root.question_id),
            None,
        )
        count = follow_ups_so_far(session)
        prior_turns = session.turns[-count - 1 : -1] if count else []
        context = "\n".join(f"Question: {t.text}\nAnswer: {t.answer}" for t in prior_turns)
        allow_follow_up = can_follow_up(session, self._plan)
        planned = next_move(session, None, self._bank, self._plan)
        next_prompt = planned.text or "Thanks for your time. Let’s look at your interview feedback."
        if preview and not allow_follow_up:
            preview(next_prompt)
        recoverable = True
        try:
            evaluation, wording = assess(
                redacted,
                turn.text,
                question.category if question else "behavioral",
                context,
                count,
                session.turn_count,
                self._settings,
                lambda result, purpose: self.record_llm_call(session, result, purpose),
                preview=preview,
                next_prompt=next_prompt,
                allow_follow_up=allow_follow_up,
                story_question=question is None
                or question.story_question
                or (bool(question.resume_prompts) and root.text != question.text),
            )
        except EvaluationError as error:
            log.warning(
                "session %s turn %d evaluation unavailable (%s)",
                session.session_id,
                session.turn_count,
                error.kind,
            )
            if error.kind == "configuration":
                raise InterviewUnavailable(
                    "The interview service cannot access Luna. Check the backend OPENAI_API_KEY, "
                    "model access and quota, then retry this answer."
                ) from error
            if allow_follow_up and error.kind != "refusal":
                raise InterviewUnavailable(
                    "The interviewer could not finish this turn. Your question is still open. "
                    "Try sending your answer again."
                ) from error
            evaluation, wording = None, None
            recoverable = error.kind != "refusal"
        if evaluation is None:
            feedback = session.feedback or Feedback(dimensions=[])
            if recoverable:
                feedback.pending_scores.append(len(session.turns) - 1)
            session.feedback = feedback
        else:
            session.feedback = include_evaluation(session, evaluation)
        move = next_move(session, wording, self._bank, self._plan)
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

    def generate_feedback(
        self, session_id: str, student_id: str, *, retry_missing: bool = False
    ) -> Session:
        """Score the interview once. The session is claimed (moved to scoring and saved) before
        scoring starts, so concurrent requests cannot double-score an answer. Completed reports
        are cached unless the student explicitly retries answers still missing feedback.
        """
        session = self.get(session_id, student_id)
        if session.state == State.COMPLETE and not (
            retry_missing and session.feedback and session.feedback.pending_scores
        ):
            return session
        if session.state == State.SCORING and self._claim_abandoned(session):
            self._move(session, State.AWAITING_FEEDBACK)
        if session.state == State.SCORING:
            raise ActionNotAllowed("feedback is already being generated; try again shortly")
        if session.state not in (State.AWAITING_FEEDBACK, State.COMPLETE):
            raise ActionNotAllowed(f"feedback not ready: session is {session.state.value}")

        self._move(session, State.SCORING)
        self._save(session)  # the claim: only one request gets past this line
        try:
            pending = session.feedback.pending_scores if session.feedback else []
            if pending:
                try:
                    recovered = recover_missed(
                        self._settings,
                        [(i, session.turns[i]) for i in pending],
                        lambda result, purpose: self.record_llm_call(session, result, purpose),
                    )
                except EvaluationError as error:
                    log.warning(
                        "session %s feedback recovery failed (%s)", session.session_id, error.kind
                    )
                    if (
                        error.kind == "configuration"
                        and not session.feedback.coaching
                        and not session.feedback.dimensions
                    ):
                        raise InterviewUnavailable(
                            "Your answers are saved. Check the backend OpenAI key, model access "
                            "and quota, then load feedback again."
                        ) from error
                else:
                    for item in recovered:
                        session.feedback = include_scores(
                            session,
                            item.turn_index,
                            [(g.dimension, g.score, g.evidence, g.rationale) for g in item.grades],
                            item.grow,
                            None,
                            False,
                        )
            feedback = verify_quotes(score(session), session)
        except Exception:
            self._move(session, State.AWAITING_FEEDBACK)  # release the claim so it can be retried
            self._save(session)
            raise
        session.feedback = feedback
        self._move(session, State.COMPLETE)
        self._save(session)
        return session

    def practice_tips(self, session: Session) -> list[str]:
        """Question-specific exercises for a report with no assessed coaching."""
        if not session.turn_count or (
            session.feedback and (session.feedback.coaching or session.feedback.dimensions)
        ):
            return []
        tips = {q.id: q.practice_tip for group in self._bank.values() for q in group}
        return list(
            dict.fromkeys(
                tips[t.question_id]
                for t in session.turns
                if t.kind == "question" and t.answer is not None and tips.get(t.question_id)
            )
        )[:3]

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
