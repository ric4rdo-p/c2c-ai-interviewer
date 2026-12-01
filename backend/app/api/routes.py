"""HTTP endpoints. No business logic: each one calls the interview service."""

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.api.schemas import (
    AnswerRequest,
    AnswerResponse,
    EndResponse,
    FeedbackResponse,
    NextItem,
    SessionView,
    StartRequest,
    StartResponse,
    current_item,
)
from app.interview.cost import session_cost
from app.interview.service import ActionNotAllowed, InterviewService, NoQuestions, SessionNotFound
from app.interview.state import InvalidTransition
from app.storage.records import State

ERROR_STATUS: dict[type[Exception], int] = {
    SessionNotFound: 404,
    ActionNotAllowed: 409,
    InvalidTransition: 409,
    NoQuestions: 503,
}


def build_router(service: InterviewService) -> APIRouter:
    router = APIRouter()

    @router.post("/sessions", response_model=StartResponse, status_code=201)
    def start_session(request: StartRequest, response: Response) -> StartResponse:
        """201 with a new interview, or 200 with the student's unfinished one."""
        session, resumed = service.start(request.student_id)
        if resumed:
            response.status_code = 200
        return StartResponse(
            session_id=session.session_id,
            resumed=resumed,
            state=session.state,
            turn_count=session.turn_count,
            next=current_item(session),
        )

    @router.get("/sessions/{session_id}", response_model=SessionView)
    def get_session(session_id: str) -> SessionView:
        session = service.get(session_id)
        return SessionView(
            session_id=session.session_id,
            state=session.state,
            turn_count=session.turn_count,
            started_at=session.started_at,
            updated_at=session.updated_at,
            current=current_item(session),
            llm_calls=len(session.llm_calls),
            cost_usd=session_cost(session),
        )

    @router.post("/sessions/{session_id}/answers", response_model=AnswerResponse)
    def submit_answer(session_id: str, request: AnswerRequest) -> AnswerResponse:
        session = service.answer(session_id, request.text)
        ended = session.state != State.IN_PROGRESS
        return AnswerResponse(
            state=session.state,
            turn_count=session.turn_count,
            next=NextItem(type="end") if ended else current_item(session),
        )

    @router.post("/sessions/{session_id}/end", response_model=EndResponse)
    def end_session(session_id: str) -> EndResponse:
        return EndResponse(state=service.end(session_id).state)

    @router.get("/sessions/{session_id}/feedback", response_model=FeedbackResponse)
    def get_feedback(session_id: str) -> FeedbackResponse:
        session = service.feedback(session_id)
        return FeedbackResponse(
            session_id=session.session_id, state=session.state, feedback=session.feedback
        )

    return router


def add_error_handlers(app: FastAPI) -> None:
    async def handle(_: Request, error: Exception) -> JSONResponse:
        status = ERROR_STATUS[type(error)]
        return JSONResponse(status_code=status, content={"detail": str(error)})

    for error_type in ERROR_STATUS:
        app.add_exception_handler(error_type, handle)
