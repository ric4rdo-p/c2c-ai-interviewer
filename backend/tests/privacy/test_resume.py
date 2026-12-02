"""Resume PDF upload tests. The PDFs in fixtures/pdf are fake resumes for invented students."""

import logging
from pathlib import Path

import pytest

import app.privacy.resume as resume_module
from app.privacy.redaction import WITHHELD, RedactedText
from app.privacy.resume import (
    MAX_BYTES,
    ResumeNotProcessed,
    ResumeNotReadable,
    ResumeTooLarge,
    redact_resume,
)

PDFS = Path(__file__).parent / "fixtures" / "pdf"
SOFIA = (PDFS / "fake_resume_sofia.pdf").read_bytes()
WILL = (PDFS / "fake_resume_will.pdf").read_bytes()


def test_pdf_resume_is_redacted():
    result = redact_resume(SOFIA)
    text = result.text.text
    assert result.text.status == "ok" and result.pages == 1
    for pii in ["Sofía", "Ramírez", "sofia.ramirez", "210.555.0163", "03/14/2010", "Elena",
                "(210) 555-0198", "Brackenridge"]:  # fmt: skip
        assert pii not in text
    for kept in ["Python", "Flask", "Science Olympiad", "Ruby on Rails", "Recipe Scaler"]:
        assert kept in text
    assert result.removed["PERSON"] >= 2 and result.removed["EMAIL"] == 1


def test_word_after_teammate_is_kept_unless_it_is_a_name():
    text = redact_resume(WILL).text.text
    assert "Baker" not in text and "will.baker27" not in text
    assert "a teammate and a mentor to rebuild" in text


@pytest.mark.parametrize(
    "data, error",
    [
        (b"hello, this is not a pdf", ResumeNotReadable),
        (b"%PDF-1.7 but then garbage", ResumeNotReadable),
        (b"%PDF-" + b"0" * MAX_BYTES, ResumeTooLarge),
    ],
)
def test_bad_uploads_are_rejected(data, error):
    with pytest.raises(error):
        redact_resume(data)


def test_unreadable_pdf_logs_no_content(caplog):
    with caplog.at_level(logging.WARNING), pytest.raises(ResumeNotReadable):
        redact_resume(b"%PDF-1.7 Sofia Ramirez 210-555-0163")
    assert "Sofia" not in caplog.text and "555" not in caplog.text


def test_failed_redaction_returns_nothing(monkeypatch):
    monkeypatch.setattr(
        resume_module, "redact", lambda text, kind: RedactedText(WITHHELD, "uncertain")
    )
    with pytest.raises(ResumeNotProcessed):
        redact_resume(SOFIA)
