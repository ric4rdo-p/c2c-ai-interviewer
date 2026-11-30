"""Cost-per-session logging. Records counts and cost, never text."""

from datetime import datetime

from app.providers.llm import LLMResult
from app.storage.records import LLMCall, Session


def record_llm_call(session: Session, result: LLMResult, *, purpose: str, at: datetime) -> None:
    session.llm_calls.append(
        LLMCall(
            purpose=purpose,
            model=result.model,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            cost_usd=result.cost_usd,
            at=at,
        )
    )
