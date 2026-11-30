from app.interview.cost import record_llm_call
from app.privacy.redaction import RedactedText
from app.providers.llm import StubLLM
from tests.factories import NOW, make_session


def test_records_counts_without_text():
    session = make_session()
    result = StubLLM().complete(RedactedText("a clean answer", "ok"))
    record_llm_call(session, result, purpose="analyze", at=NOW)
    (call,) = session.llm_calls
    assert call.purpose == "analyze" and call.input_tokens >= 1
    assert "clean answer" not in call.model_dump_json()
