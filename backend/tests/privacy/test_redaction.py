from app.privacy.redaction import redact


def test_stub_says_it_has_not_redacted():
    assert redact("a fake answer").status == "stub"
