"""Shapes of what gets stored: redacted transcripts, feedback and session metadata only."""

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class State(StrEnum):
    CREATED = "created"
    IN_PROGRESS = "in_progress"
    AWAITING_FEEDBACK = "awaiting_feedback"
    SCORING = "scoring"  # one request has claimed the session and is generating feedback
    COMPLETE = "complete"


class Turn(BaseModel):
    """One question or follow-up asked, and the answer to it."""

    kind: Literal["question", "follow_up"]
    question_id: str | None = None
    text: str
    asked_at: datetime
    answer: str | None = None  # redacted text only
    answered_at: datetime | None = None


class LLMCall(BaseModel):
    """One logged LLM call: counts and cost, never the text."""

    purpose: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    at: datetime


class Evidence(BaseModel):
    rationale: str | None = None
    quote: str
    turn_index: int


class DimensionScore(BaseModel):
    dimension: str
    level: Literal["developing", "solid", "strong"]
    evidence: list[Evidence] = Field(default_factory=list)


class AnswerCoaching(BaseModel):
    turn_index: int
    glow: str | None = None
    glow_quote: str | None = None
    strengths: dict[str, str]
    grow: str
    has_gap: bool


class FeedbackBase(BaseModel):
    dimensions: list[DimensionScore]
    note: str = ""


class Feedback(FeedbackBase):
    pending_scores: list[int] = Field(default_factory=list)
    coaching: list[AnswerCoaching] = Field(default_factory=list)


class User(BaseModel):
    """A demo login account, created by C2C staff. The user ID is generated, never a name."""

    user_id: str
    password_hash: str
    created_at: datetime
    failed_logins: int = 0
    locked_until: datetime | None = None


class LoginToken(BaseModel):
    """One login. Only hashes are kept: of the cookie's token and of the access code used."""

    token_hash: str
    user_id: str
    code_hash: str
    created_at: datetime
    expires_at: datetime


class Session(BaseModel):
    session_id: str
    student_id: str  # opaque: a hash of the student's user ID
    state: State
    started_at: datetime
    updated_at: datetime
    turn_count: int = 0  # answers received so far
    turns: list[Turn] = Field(default_factory=list)
    llm_calls: list[LLMCall] = Field(default_factory=list)
    feedback: Feedback | None = None
    version: int = 0  # bumped on every save, so an out-of-date copy can't overwrite newer data

    def open_turn(self) -> Turn | None:
        """The question or follow-up still waiting for an answer, if any."""
        if self.turns and self.turns[-1].answer is None:
            return self.turns[-1]
        return None
