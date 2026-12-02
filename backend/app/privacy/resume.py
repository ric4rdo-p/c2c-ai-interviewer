"""Resume upload: pull the text out of a PDF in memory, then redact it.

The file and its text are never written to disk, stored or logged. Only the redacted text
leaves this module.
"""

import logging
import re
from collections import Counter
from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader

from app.privacy.redaction import RedactedText, redact

log = logging.getLogger("ai_interviewer")

MAX_BYTES = 2_000_000  # a one or two page resume is well under 1 MB
MAX_PAGES = 4
LABEL = re.compile(r"<([A-Z_]+)>")  # the labels redaction puts in place of PII
GAP = re.compile(r" {3,}")  # layout mode pads columns with runs of spaces
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")  # bullet glyphs come out as control chars


class ResumeTooLarge(Exception):
    pass


class ResumeNotReadable(Exception):
    """Not a PDF, damaged, or has no text layer (for example a scanned image)."""


class ResumeNotProcessed(Exception):
    """Redaction failed, so no text is returned. The student can upload it again."""


@dataclass(frozen=True)
class RedactedResume:
    text: RedactedText
    pages: int
    removed: dict[str, int]  # label -> how many times it was used, e.g. {"PERSON": 3}


def pdf_text(data: bytes) -> tuple[str, int]:
    """The text of a PDF and its page count."""
    if len(data) > MAX_BYTES:
        raise ResumeTooLarge(f"resume must be under {MAX_BYTES // 1_000_000} MB")
    if not data.startswith(b"%PDF-"):
        raise ResumeNotReadable("upload a PDF file")
    try:
        reader = PdfReader(BytesIO(data))
        if len(reader.pages) > MAX_PAGES:
            raise ResumeNotReadable(f"resume must be {MAX_PAGES} pages or fewer")
        text = "\n".join(
            _page_lines(page.extract_text(extraction_mode="layout") or "") for page in reader.pages
        )
    except ResumeNotReadable:
        raise
    except Exception as error:
        # Only the error type is logged: the message could contain text from the file.
        log.warning("resume pdf could not be read (%s)", type(error).__name__)
        raise ResumeNotReadable("this PDF could not be read; try saving it again") from None
    if not text.strip():
        raise ResumeNotReadable("no text found; a scanned image of a resume can't be read")
    return text, len(reader.pages)


def _page_lines(layout_text: str) -> str:
    """Tidy layout-mode text: one line per visual line, with wide gaps shown as " | ".

    Layout mode keeps the name on its own line. Plain mode can run it into the contact line
    ("Sofía Ramírezsofia.ramirez@..."), which hides the name from the header rule.
    """
    lines = []
    for line in layout_text.splitlines():
        line = CONTROL.sub("•", line).strip()
        if line:
            lines.append(GAP.sub(" | ", line))
    return "\n".join(lines)


def redact_resume(data: bytes) -> RedactedResume:
    text, pages = pdf_text(data)
    redacted = redact(text, kind="resume")
    if redacted.status != "ok":
        raise ResumeNotProcessed("your resume could not be processed; please upload it again")
    removed = Counter(LABEL.findall(redacted.text))
    return RedactedResume(text=redacted, pages=pages, removed=dict(removed))
