"""PII redaction. The only module that produces RedactedText.

`redact` replaces every PII span it finds with a label such as <PERSON> or <EMAIL> and marks
the result "ok". If detection fails for any reason, it fails closed: the result is marked
"uncertain" and holds none of the original text, so nothing can store or send it by mistake.
"""

import logging
from dataclasses import dataclass
from typing import Literal

from presidio_analyzer import RecognizerResult

from app.privacy.detection import TextKind, find_pii

log = logging.getLogger("ai_interviewer")

WITHHELD = "<REDACTION FAILED>"
LABELS = {"EMAIL_ADDRESS": "EMAIL", "PHONE_NUMBER": "PHONE"}


@dataclass(frozen=True)
class RedactedText:
    text: str
    status: Literal["ok", "uncertain"]


def redact(text: str, *, kind: TextKind) -> RedactedText:
    """kind is "answer" for interview answers or "resume" for resume text (see detection.py)."""
    try:
        spans = find_pii(text, kind)
    except Exception as error:
        # Only the error type is logged: the message could contain the text itself.
        log.error("redaction failed (%s); text withheld", type(error).__name__)
        return RedactedText(text=WITHHELD, status="uncertain")
    return RedactedText(text=replace_spans(text, spans), status="ok")


def replace_spans(text: str, spans: list[RecognizerResult]) -> str:
    """Replace each span with its label. Overlapping spans merge into one, so no part of
    either survives, and take the label of the span that starts first (the longer on a tie)."""
    merged: list[tuple[int, int, str]] = []
    for span in sorted(spans, key=lambda s: (s.start, -(s.end - s.start))):
        if merged and span.start < merged[-1][1]:
            start, end, label = merged[-1]
            merged[-1] = (start, max(end, span.end), label)
        else:
            merged.append((span.start, span.end, LABELS.get(span.entity_type, span.entity_type)))
    for start, end, label in reversed(merged):
        text = f"{text[:start]}<{label}>{text[end:]}"
    return text
