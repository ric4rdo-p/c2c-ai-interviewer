"""FastAPI app setup only. Run with: uvicorn app.main:create_app --factory"""

from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import add_error_handlers, build_router
from app.core.settings import Settings
from app.interview.cost import load_prices
from app.interview.questions import load_bank
from app.interview.service import InterviewService
from app.storage.repository import SessionRepository


def create_app(
    settings: Settings | None = None, clock: Callable[[], datetime] | None = None
) -> FastAPI:
    settings = settings or Settings()
    repository = SessionRepository(settings.database_url)
    service = InterviewService(
        repository,
        load_bank(settings.questions_path),
        load_prices(settings.prices_path),
        settings,
        clock or (lambda: datetime.now(UTC)),
    )

    app = FastAPI(title="AI Interviewer API (skeleton)", version="0.1.0")
    app.state.repository = repository
    if settings.frontend_origin:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[settings.frontend_origin],
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type", "X-Access-Code"],
        )
    add_error_handlers(app)
    app.include_router(build_router(service, settings))
    return app
