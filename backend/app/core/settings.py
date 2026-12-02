"""Settings, read from environment variables and from backend/.env.

Names match .env.example (DATABASE_URL, FRONTEND_ORIGIN, ACCESS_CODES, LLM_MODEL...).
Real environment variables win over the .env file. Empty values fall back to the defaults.
"""

from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_ignore_empty=True,
        extra="ignore",  # .env also holds keys for other parts of the app
        frozen=True,
    )

    # A relative SQLite path is relative to backend/, wherever the app is started from.
    database_url: str = "sqlite:///data/interviewer.db"
    questions_path: Path = BACKEND_DIR / "content" / "questions.json"
    prices_path: Path = BACKEND_DIR / "content" / "llm_prices.json"
    frontend_origin: str | None = None  # the only origin CORS allows; unset allows none
    # Pilot access: a student enters one of these codes, with their user ID and password, to log
    # in. Removing a code logs out everyone who used it. Empty lets no one in.
    access_codes: Annotated[frozenset[str], NoDecode] = frozenset()
    gemini_api_key: SecretStr | None = None
    hf_token: SecretStr | None = None
    gemini_model: str = "gemini-3.1-flash-lite"
    hf_model: str = "Qwen/Qwen3-32B"
    login_ttl_hours: int = Field(default=8, ge=1, le=24 * 7)  # how long a login lasts
    cookie_secure: bool = False  # true once the app is served over HTTPS
    llm_model: str = "gpt-6-luna"  # must have an entry in the price table
    max_turns: int = Field(default=12, ge=1, le=12)  # answers per session, follow-ups included
    max_follow_ups: int = Field(default=1, ge=0, le=2)  # per question
    # A scoring claim older than this is treated as abandoned (the server stopped mid-scoring).
    scoring_timeout_s: int = Field(default=300, ge=1)
    # Question mix per session, by category in the question bank.
    question_plan: tuple[str, ...] = (
        "behavioral",
        "behavioral",
        "behavioral",
        "behavioral",
        "technical",
        "technical",
    )

    @field_validator("access_codes", mode="before")
    @classmethod
    def _split_codes(cls, value: Any) -> Any:
        """ACCESS_CODES is comma-separated in .env."""
        if isinstance(value, str):
            return frozenset(code.strip() for code in value.split(",") if code.strip())
        return value

    @field_validator("database_url")
    @classmethod
    def _anchor_sqlite_path(cls, value: str) -> str:
        url = make_url(value)
        path = url.database
        if url.get_backend_name() != "sqlite" or not path or path == ":memory:":
            return value
        if Path(path).is_absolute():
            return value
        return url.set(database=str((BACKEND_DIR / path).resolve())).render_as_string(
            hide_password=False
        )
