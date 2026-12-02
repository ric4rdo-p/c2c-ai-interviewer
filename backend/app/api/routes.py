"""HTTP endpoints. No business logic: each one checks the access code and calls the service.

Every request must send the student's access code in the X-Access-Code header. A student can
only reach their own sessions; anyone else's return 404, the same as a session that doesn't
exist.
"""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import JSONResponse

from app.api.schemas import (
    AnswerRequest,
    AnswerResponse,
    EndResponse,
    FeedbackResponse,
    NextItem,
    ResumeRedactionResponse,
    SessionView,
    StartResponse,
    current_item,
)
from app.core.access import student_for_code
from app.core.settings import Settings
from app.interview.service import (
    ActionNotAllowed,
    AnswerNotProcessed,
    InterviewService,
    NoQuestions,
    SessionNotFound,
)
from app.interview.state import InvalidTransition
from app.privacy.resume import (
    MAX_BYTES,
    ResumeNotProcessed,
    ResumeNotReadable,
    ResumeTooLarge,
    redact_resume,
)
from app.storage.records import Session, State
from app.storage.repository import StaleSession

ERROR_STATUS: dict[type[Exception], int] = {
    SessionNotFound: 404,
    ActionNotAllowed: 409,
    InvalidTransition: 409,
    StaleSession: 409,
    AnswerNotProcessed: 503,
    NoQuestions: 503,
    ResumeTooLarge: 413,
    ResumeNotReadable: 422,
    ResumeNotProcessed: 503,
}
SAFE_MESSAGES: dict[type[Exception], str] = {
    StaleSession: "this session was changed by another request; reload it and try again",
}


def build_router(service: InterviewService, settings: Settings) -> APIRouter:
    def current_student(
        x_access_code: Annotated[str | None, Header()] = None,
    ) -> str:
        student_id = student_for_code(x_access_code or "", settings.access_codes)
        if student_id is None:
            raise HTTPException(status_code=401, detail="missing or invalid access code")
        return student_id

    Student = Annotated[str, Depends(current_student)]
    router = APIRouter()

    @router.post("/sessions", response_model=StartResponse, status_code=201)
    def start_session(student: Student, response: Response) -> StartResponse:
        """201 with a new interview, or 200 with the student's unfinished one."""
        session, resumed = service.start(student)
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
    def get_session(session_id: str, student: Student) -> SessionView:
        session = service.get(session_id, student)
        return SessionView(
            session_id=session.session_id,
            state=session.state,
            turn_count=session.turn_count,
            started_at=session.started_at,
            updated_at=session.updated_at,
            current=current_item(session),
        )

    @router.post("/sessions/{session_id}/answers", response_model=AnswerResponse)
    def submit_answer(session_id: str, request: AnswerRequest, student: Student) -> AnswerResponse:
        session = service.answer(session_id, student, request.text)
        ended = session.state != State.IN_PROGRESS
        return AnswerResponse(
            state=session.state,
            turn_count=session.turn_count,
            next=NextItem(type="end") if ended else current_item(session),
        )

    @router.post("/sessions/{session_id}/end", response_model=EndResponse)
    def end_session(session_id: str, student: Student) -> EndResponse:
        return EndResponse(state=service.end(session_id, student).state)

    @router.post("/sessions/{session_id}/feedback", response_model=FeedbackResponse)
    def generate_feedback(session_id: str, student: Student) -> FeedbackResponse:
        """Score the interview once it has ended. Safe to call again: returns the same result."""
        return _feedback_response(service.generate_feedback(session_id, student))

    @router.get("/sessions/{session_id}/feedback", response_model=FeedbackResponse)
    def get_feedback(session_id: str, student: Student) -> FeedbackResponse:
        """Read feedback that was already generated. 409 until then."""
        return _feedback_response(service.feedback(session_id, student))

    @router.post("/resumes/redact", response_model=ResumeRedactionResponse)
    def redact_resume_upload(
        student: Student, file: Annotated[UploadFile, File()]
    ) -> ResumeRedactionResponse:
        """Redact an uploaded PDF resume and return only the redacted text. Nothing is stored."""
        resume = redact_resume(file.file.read(MAX_BYTES + 1))
        return ResumeRedactionResponse(
            redacted_text=resume.text.text, pages=resume.pages, removed=resume.removed
        )

    return router


def _feedback_response(session: Session) -> FeedbackResponse:
    return FeedbackResponse(
        session_id=session.session_id, state=session.state, feedback=session.feedback
    )


def add_error_handlers(app: FastAPI) -> None:
    async def handle(_: Request, error: Exception) -> JSONResponse:
        # Walk the class hierarchy so a subclass of a listed error gets its parent's status.
        known = next(cls for cls in type(error).__mro__ if cls in ERROR_STATUS)
        message = SAFE_MESSAGES.get(known, str(error))
        return JSONResponse(status_code=ERROR_STATUS[known], content={"detail": message})

    for error_type in ERROR_STATUS:
        app.add_exception_handler(error_type, handle)
