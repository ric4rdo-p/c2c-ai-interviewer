"""HTTP endpoints. No business logic: each one checks the login and calls a service.

A student logs in with an access code, user ID and password (POST /auth/login), which sets an
HttpOnly cookie. Every other endpoint needs that cookie. A student can only reach their own
sessions; anyone else's return 404, the same as a session that doesn't exist. Every POST from a
browser must come from the configured frontend origin.
"""

import asyncio
import json
import logging
from typing import Annotated

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.api.schemas import (
    AnswerRequest,
    AnswerResponse,
    EndResponse,
    FeedbackQuestion,
    FeedbackResponse,
    InterviewFeedback,
    LoginRequest,
    LoginResponse,
    NextItem,
    ResumeOpenerRequest,
    ResumeRedactionResponse,
    SessionView,
    StartResponse,
    StreamAnswerRequest,
    current_item,
)
from app.core.auth import student_id_for
from app.core.login import LoginFailed, LoginService, NotLoggedIn
from app.core.settings import Settings
from app.feedback.highlights import highlights
from app.feedback.scoring import coaching_note
from app.interview.service import (
    ActionNotAllowed,
    AnswerNotProcessed,
    InterviewService,
    InterviewUnavailable,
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
    InterviewUnavailable: 503,
    NoQuestions: 503,
    ResumeTooLarge: 413,
    ResumeNotReadable: 422,
    ResumeNotProcessed: 503,
    LoginFailed: 401,
    NotLoggedIn: 401,
}
SAFE_MESSAGES: dict[type[Exception], str] = {
    StaleSession: "this session was changed by another request; reload it and try again",
    LoginFailed: "access code, user ID or password is wrong",
    NotLoggedIn: "not logged in",
}
LOGIN_COOKIE = "c2c_login"


def build_router(service: InterviewService, logins: LoginService, settings: Settings) -> APIRouter:
    def same_origin_posts(request: Request, origin: Annotated[str | None, Header()] = None) -> None:
        """Browsers always send Origin on a POST. One from anywhere but the frontend is refused,
        so another site can't use a student's cookie. Clients with no Origin (scripts, tests)
        pass; they have no browser cookie to borrow."""
        if request.method == "POST" and origin is not None and origin != settings.frontend_origin:
            raise HTTPException(status_code=403, detail="request from an unknown origin")

    LoginCookie = Annotated[str, Cookie(alias=LOGIN_COOKIE)]

    def current_user(c2c_login: LoginCookie = "") -> str:
        return logins.user_for_token(c2c_login)

    def current_student(user_id: Annotated[str, Depends(current_user)]) -> str:
        return student_id_for(user_id)

    Student = Annotated[str, Depends(current_student)]
    router = APIRouter(dependencies=[Depends(same_origin_posts)])

    @router.post("/auth/login", response_model=LoginResponse)
    def log_in(request: LoginRequest, response: Response) -> LoginResponse:
        token = logins.log_in(request.access_code, request.user_id, request.password)
        response.set_cookie(
            LOGIN_COOKIE,
            token,
            max_age=settings.login_ttl_hours * 3600,
            path="/",
            httponly=True,
            samesite="strict",
            secure=settings.cookie_secure,
        )
        return LoginResponse(user_id=request.user_id)

    @router.post("/auth/logout", status_code=204)
    def log_out(response: Response, c2c_login: LoginCookie = "") -> None:
        logins.log_out(c2c_login)
        response.delete_cookie(
            LOGIN_COOKIE, path="/", httponly=True, samesite="strict", secure=settings.cookie_secure
        )

    @router.get("/auth/status", response_model=LoginResponse | None)
    def login_status(response: Response, c2c_login: LoginCookie = "") -> LoginResponse | None:
        response.headers["Cache-Control"] = "no-store"
        try:
            return LoginResponse(user_id=logins.user_for_token(c2c_login))
        except NotLoggedIn:
            return None

    @router.get("/auth/me", response_model=LoginResponse)
    def who_am_i(user_id: Annotated[str, Depends(current_user)]) -> LoginResponse:
        return LoginResponse(user_id=user_id)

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

    @router.post("/sessions/{session_id}/opener", response_model=NextItem)
    def resume_opener(session_id: str, request: ResumeOpenerRequest, student: Student) -> NextItem:
        turn = service.resume_opener(session_id, student, request.topic, request.resume_text)
        return NextItem(type=turn.kind, text=turn.text, question_id=turn.question_id)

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
        return _answer_response(session)

    @router.post("/sessions/{session_id}/answers/stream")
    async def stream_answer(session_id: str, request: StreamAnswerRequest, student: Student):
        current = await run_in_threadpool(service.get, session_id, student)
        if current.turn_count != request.expected_turn or current.state != State.IN_PROGRESS:
            raise ActionNotAllowed("this interview already advanced")

        async def events():
            loop = asyncio.get_running_loop()
            queue: asyncio.Queue[dict] = asyncio.Queue()

            def emit(event: dict) -> None:
                loop.call_soon_threadsafe(queue.put_nowait, event)

            def process() -> None:
                try:
                    session = service.answer(
                        session_id,
                        student,
                        request.text,
                        expected_turn=request.expected_turn,
                        preview=lambda text: emit({"type": "preview", "text": text}),
                    )
                    emit({"type": "result", "answer": _answer_response(session).model_dump()})
                except tuple(ERROR_STATUS) as exc:
                    code = next(cls for cls in ERROR_STATUS if isinstance(exc, cls))
                    emit(
                        {
                            "type": "error",
                            "status": ERROR_STATUS[code],
                            "detail": SAFE_MESSAGES.get(code, str(exc)),
                        }
                    )
                except Exception:
                    logging.getLogger("ai_interviewer").error(
                        "answer stream failed for session %s", session_id
                    )
                    emit(
                        {
                            "type": "error",
                            "status": 500,
                            "detail": "Could not finish this turn. Try again.",
                        }
                    )

            yield '{"type":"processing"}\n'
            worker = asyncio.create_task(run_in_threadpool(process))
            try:
                while True:
                    event = await queue.get()
                    yield json.dumps(event) + "\n"
                    if event["type"] in ("error", "result"):
                        break
            finally:
                await asyncio.shield(worker)

        return StreamingResponse(
            events(),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    @router.post("/sessions/{session_id}/end", response_model=EndResponse)
    def end_session(session_id: str, student: Student) -> EndResponse:
        return EndResponse(state=service.end(session_id, student).state)

    @router.post("/sessions/{session_id}/feedback", response_model=FeedbackResponse)
    def generate_feedback(
        session_id: str, student: Student, retry_missing: bool = False
    ) -> FeedbackResponse:
        """Score the interview once it has ended. Safe to call again: returns the same result."""
        session = service.generate_feedback(session_id, student, retry_missing=retry_missing)
        return _feedback_response(session, service.practice_tips(session))

    @router.get("/sessions/{session_id}/feedback", response_model=FeedbackResponse)
    def get_feedback(session_id: str, student: Student) -> FeedbackResponse:
        """Read feedback that was already generated. 409 until then."""
        session = service.feedback(session_id, student)
        return _feedback_response(session, service.practice_tips(session))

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


def _answer_response(session: Session) -> AnswerResponse:
    return AnswerResponse(
        state=session.state,
        turn_count=session.turn_count,
        next=current_item(session) if session.state == State.IN_PROGRESS else NextItem(type="end"),
    )


def _feedback_response(session: Session, tips: list[str]) -> FeedbackResponse:
    questions = []
    number = 0
    for turn in session.turns:
        if turn.kind == "question":
            number += 1
        questions.append(FeedbackQuestion(number=number, kind=turn.kind, text=turn.text))
    glows, grows = highlights(session)
    return FeedbackResponse(
        session_id=session.session_id,
        state=session.state,
        feedback=InterviewFeedback(
            practice_tips=tips,
            can_retry=bool(session.feedback.pending_scores),
            dimensions=session.feedback.dimensions,
            note=coaching_note(session.feedback.note),
            questions=questions,
            glows=glows,
            grows=grows,
        ),
    )


def add_error_handlers(app: FastAPI) -> None:
    async def handle(_: Request, error: Exception) -> JSONResponse:
        # Walk the class hierarchy so a subclass of a listed error gets its parent's status.
        known = next(cls for cls in type(error).__mro__ if cls in ERROR_STATUS)
        message = SAFE_MESSAGES.get(known, str(error))
        return JSONResponse(status_code=ERROR_STATUS[known], content={"detail": message})

    for error_type in ERROR_STATUS:
        app.add_exception_handler(error_type, handle)
