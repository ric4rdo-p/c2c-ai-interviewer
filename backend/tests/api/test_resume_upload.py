from pathlib import Path

import app.privacy.resume as resume_module
from app.privacy.redaction import WITHHELD, RedactedText

SOFIA = Path(__file__).parents[1] / "privacy" / "fixtures" / "pdf" / "fake_resume_sofia.pdf"


def upload(client, data: bytes, **kwargs):
    files = {"file": ("resume.pdf", data, "application/pdf")}
    return client.post("/resumes/redact", files=files, **kwargs)


def test_upload_returns_only_redacted_text(client):
    r = upload(client, SOFIA.read_bytes())
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"redacted_text", "pages", "removed"}
    assert "Ramírez" not in r.text and "sofia.ramirez" not in r.text
    assert "<PERSON>" in body["redacted_text"] and body["removed"]["PERSON"] >= 2


def test_upload_needs_a_login(make_client):
    assert upload(make_client(logged_in=False), SOFIA.read_bytes()).status_code == 401


def test_upload_stores_nothing(client):
    upload(client, SOFIA.read_bytes())
    assert client.app.state.repository.unfinished_session("anyone") is None


def test_bad_upload_errors(client):
    assert upload(client, b"not a pdf").status_code == 422
    assert upload(client, b"%PDF-" + b"0" * resume_module.MAX_BYTES).status_code == 413
    assert client.post("/resumes/redact").status_code == 422  # no file at all


def test_failed_redaction_is_503_with_no_text(client, monkeypatch):
    monkeypatch.setattr(
        resume_module, "redact", lambda text, kind: RedactedText(WITHHELD, "uncertain")
    )
    r = upload(client, SOFIA.read_bytes())
    assert r.status_code == 503 and "upload it again" in r.json()["detail"]
    assert "Brackenridge" not in r.text


def test_uploaded_fixture_names_a_real_project_in_opening_question(client):
    resume = upload(client, SOFIA.read_bytes()).json()
    sid = client.post("/sessions").json()["session_id"]
    result = client.post(f"/sessions/{sid}/opener", json={"resume_text": resume["redacted_text"]})
    result.raise_for_status()
    assert any(
        name in result.json()["text"] for name in ("Bluebonnet Bloom Tracker", "Recipe Scaler")
    )
