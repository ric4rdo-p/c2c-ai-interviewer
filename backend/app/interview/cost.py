"""Cost-per-session logging. Records token counts and cost for every LLM call, never text."""

import json
import logging
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

from app.providers.llm import LLMResult
from app.storage.records import LLMCall, Session

log = logging.getLogger("ai_interviewer")

Prices = dict[str, "Price"]


class Price(BaseModel):
    """USD per 1 million tokens."""

    input: float = Field(ge=0)
    output: float = Field(ge=0)


class UnknownModel(Exception):
    """The model has no entry in the price table, so its cost can't be recorded."""


def load_prices(path: Path) -> Prices:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {model: Price(**price) for model, price in raw["per_million_tokens"].items()}


def check_priced(model: str, prices: Prices) -> None:
    """Raise UnknownModel if the model has no price. The app checks its configured model at
    startup, so a missing price stops the server before any paid call is made."""
    if model not in prices:
        raise UnknownModel(f"no price for model {model!r}; add it to the price table")


def call_cost(model: str, input_tokens: int, output_tokens: int, prices: Prices) -> float:
    check_priced(model, prices)
    price = prices[model]
    return (input_tokens * price.input + output_tokens * price.output) / 1_000_000


def record_llm_call(
    session: Session, result: LLMResult, *, purpose: str, at: datetime, prices: Prices
) -> LLMCall:
    """Add the call to the session and log its counts and cost against the session ID."""
    call = LLMCall(
        purpose=purpose,
        model=result.model,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        cost_usd=call_cost(result.model, result.input_tokens, result.output_tokens, prices),
        at=at,
    )
    session.llm_calls.append(call)
    log.info(
        "llm call: session %s, %s, %s, %d in, %d out, $%.6f",
        session.session_id,
        purpose,
        call.model,
        call.input_tokens,
        call.output_tokens,
        call.cost_usd,
    )
    return call


def session_cost(session: Session) -> float:
    """Total USD spent on LLM calls in this session."""
    return round(sum(call.cost_usd for call in session.llm_calls), 6)
