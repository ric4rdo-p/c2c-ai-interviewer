"""What the API accepts and returns."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.feedback.highlights import Highlight
from app.storage.records import FeedbackBase, Session, State


class LoginRequest(BaseModel):
    access_code: str = Field(min_length=1, max_length=128)
    user_id: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)  # capped: hashing cost grows with length


class LoginResponse(BaseModel):
    user_id: str


class ResumeOpenerRequest(BaseModel):
    topic: Literal["project", "service", "work"] | None = None
    resume_text: str = Field(default="", max_length=12000)


class AnswerRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class StreamAnswerRequest(AnswerRequest):
    expected_turn: int = Field(ge=0, le=12)


class NextItem(BaseModel):
    type: Literal["question", "follow_up", "end"]
    text: str | None = None
    question_id: str | None = None


class StartResponse(BaseModel):
    session_id: str
    resumed: bool  # True when this is the student's unfinished interview, not a new one
    state: State
    turn_count: int
    next: NextItem


class AnswerResponse(BaseModel):
    state: State
    turn_count: int
    next: NextItem


class SessionView(BaseModel):
    session_id: str
    state: State
    turn_count: int
    started_at: datetime
    updated_at: datetime
    current: NextItem | None = None


class EndResponse(BaseModel):
    state: State


class FeedbackQuestion(BaseModel):
    number: int
    kind: Literal["question", "follow_up"]
    text: str


class InterviewFeedback(FeedbackBase):
    can_retry: bool
    practice_tips: list[str]
    glows: list[Highlight]
    grows: list[Highlight]
    questions: list[FeedbackQuestion]


class FeedbackResponse(BaseModel):
    session_id: str
    state: State
    feedback: InterviewFeedback


def current_item(session: Session) -> NextItem | None:
    turn = session.open_turn()
    if turn is None:
        return None
    return NextItem(type=turn.kind, text=turn.text, question_id=turn.question_id)


class ResumeRedactionResponse(BaseModel):
    """The redacted resume text. The original file and text are never stored or returned."""

    redacted_text: str
    pages: int
    removed: dict[str, int]  # label -> count, e.g. {"PERSON": 3, "EMAIL": 1}
