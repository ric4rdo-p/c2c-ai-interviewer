"""What the API accepts and returns."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.storage.records import Feedback, Session, State


class StartRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=128)


class AnswerRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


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
    llm_calls: int = 0
    cost_usd: float = 0.0  # total spent on LLM calls so far


class EndResponse(BaseModel):
    state: State


class FeedbackResponse(BaseModel):
    session_id: str
    state: State
    feedback: Feedback


def current_item(session: Session) -> NextItem | None:
    turn = session.open_turn()
    if turn is None:
        return None
    return NextItem(type=turn.kind, text=turn.text, question_id=turn.question_id)
