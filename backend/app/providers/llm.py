"""LLM adapter. It accepts only RedactedText, and only text verified as clean.

STUB: StubLLM returns a fixed string at zero cost. The real model adapter and price table
come with the LLM and cost-per-session tasks.
"""

from dataclasses import dataclass
from typing import Protocol

from app.privacy.redaction import RedactedText


class RedactionNotVerified(Exception):
    """The text was not verified as clean, so it must not be sent. Fail closed."""


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class LLMProvider(Protocol):
    def complete(self, prompt: RedactedText) -> LLMResult: ...


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)  # placeholder until real API token counts are used


class StubLLM:
    def complete(self, prompt: RedactedText) -> LLMResult:
        if not isinstance(prompt, RedactedText):
            raise TypeError("The LLM provider accepts only RedactedText.")
        if prompt.status != "ok":
            raise RedactionNotVerified(f"redaction status is {prompt.status!r}; not sending")
        output = "[stub llm response]"
        return LLMResult(
            text=output,
            model="stub-model",
            input_tokens=_estimate_tokens(prompt.text),
            output_tokens=_estimate_tokens(output),
            cost_usd=0.0,
        )
