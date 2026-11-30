"""PII redaction. The only module that produces RedactedText.

STUB: `redact` returns the text unchanged and says so (status "stub"). The PII redaction
service task replaces the body with Presidio + spaCy + custom rules and returns "ok", or
"uncertain" when it cannot verify the result. Until then, use fake data only.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class RedactedText:
    text: str
    status: Literal["ok", "uncertain", "stub"]


def redact(text: str) -> RedactedText:
    return RedactedText(text=text, status="stub")
