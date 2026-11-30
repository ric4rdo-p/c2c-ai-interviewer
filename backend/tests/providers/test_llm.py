import pytest

from app.privacy.redaction import RedactedText
from app.providers.llm import RedactionNotVerified, StubLLM


def test_rejects_plain_strings():
    with pytest.raises(TypeError):
        StubLLM().complete("raw text with a name")


@pytest.mark.parametrize("status", ["uncertain", "stub"])
def test_refuses_unverified_text(status):
    with pytest.raises(RedactionNotVerified):
        StubLLM().complete(RedactedText("maybe clean", status))
