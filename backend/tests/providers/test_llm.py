import pytest

from app.privacy.redaction import RedactedText
from app.providers.llm import RedactionNotVerified, StubLLM


def test_rejects_plain_strings():
    with pytest.raises(TypeError):
        StubLLM().complete("raw text with a name")


def test_refuses_unverified_text():
    with pytest.raises(RedactionNotVerified):
        StubLLM().complete(RedactedText("maybe clean", "uncertain"))
