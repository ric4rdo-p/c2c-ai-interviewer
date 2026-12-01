import logging

import pytest

from app.interview.cost import (
    Price,
    UnknownModel,
    call_cost,
    load_prices,
    record_llm_call,
    session_cost,
)
from app.interview.questions import load_bank
from app.interview.service import InterviewService
from app.privacy.redaction import RedactedText
from app.providers.llm import LLMResult, StubLLM
from app.storage.records import State
from app.storage.repository import SessionRepository
from tests.conftest import fake_settings
from tests.factories import NOW, make_session

PRICES = {"gpt-6-luna": Price(input=0.10, output=0.50), "stub-model": Price(input=0, output=0)}


def luna_result(input_tokens: int, output_tokens: int) -> LLMResult:
    return LLMResult(
        text="fake output",
        model="gpt-6-luna",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )


def test_cost_uses_per_million_prices():
    assert call_cost("gpt-6-luna", 1_000_000, 1_000_000, PRICES) == pytest.approx(0.60)
    assert call_cost("gpt-6-luna", 2_000, 500, PRICES) == pytest.approx(0.00045)


def test_unknown_model_fails_instead_of_costing_zero():
    with pytest.raises(UnknownModel):
        call_cost("some-new-model", 10, 10, PRICES)


def test_prices_cannot_be_negative():
    with pytest.raises(ValueError):
        Price(input=-1, output=0)


def test_price_file_covers_the_real_and_stub_models():
    prices = load_prices(fake_settings().prices_path)
    assert {"gpt-6-luna", "stub-model"} <= prices.keys()


def test_records_and_logs_counts_without_text(caplog):
    session = make_session()
    result = StubLLM().complete(RedactedText("a clean answer", "ok"))
    with caplog.at_level(logging.INFO):
        call = record_llm_call(session, result, purpose="analyze", at=NOW, prices=PRICES)
    assert session.llm_calls == [call]
    assert call.purpose == "analyze" and call.input_tokens >= 1 and call.cost_usd == 0
    assert "clean answer" not in call.model_dump_json()
    assert "clean answer" not in caplog.text
    assert session.session_id in caplog.text


def test_session_cost_adds_up_every_call():
    session = make_session()
    record_llm_call(session, luna_result(2_000, 500), purpose="analyze", at=NOW, prices=PRICES)
    record_llm_call(session, luna_result(8_000, 1_000), purpose="score", at=NOW, prices=PRICES)
    assert session_cost(session) == pytest.approx(0.00045 + 0.0013)


def make_service() -> InterviewService:
    settings = fake_settings()
    repository = SessionRepository(settings.database_url)
    repository.create_schema()
    return InterviewService(
        repository, load_bank(settings.questions_path), PRICES, settings, lambda: NOW
    )


def test_service_records_calls_at_the_current_time():
    service = make_service()
    session, _ = service.start("stu-1")
    call = service.record_llm_call(session, luna_result(2_000, 500), purpose="analyze")
    assert call.at == NOW and session.llm_calls == [call]


def test_service_logs_session_total_when_it_finishes(caplog):
    service = make_service()
    session, _ = service.start("stu-1")
    service.end(session.session_id, "stu-1")
    with caplog.at_level(logging.INFO):
        assert service.generate_feedback(session.session_id, "stu-1").state == State.COMPLETE
    assert f"session {session.session_id} cost: 0 llm calls, $0.000000" in caplog.text
