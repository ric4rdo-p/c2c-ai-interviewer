"""Settings, read from environment variables prefixed with AI_INTERVIEWER_."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AI_INTERVIEWER_", frozen=True)

    database_url: str = "sqlite:///interviews.db"
    questions_path: Path = BACKEND_DIR / "content" / "questions.json"
    prices_path: Path = BACKEND_DIR / "content" / "llm_prices.json"
    frontend_origin: str | None = None  # the only origin CORS allows; unset allows none
    max_turns: int = Field(default=12, ge=1, le=12)  # answers per session, follow-ups included
    max_follow_ups: int = Field(default=1, ge=0, le=2)  # per question
    idle_timeout_s: int = Field(default=1800, ge=1)
    # Question mix per session. "track" is replaced by the student's chosen track.
    question_plan: tuple[str, ...] = (
        "behavioral",
        "behavioral",
        "technical",
        "technical",
        "track",
        "track",
    )
