from sqlalchemy.engine import make_url

from app.core.access import student_for_code
from app.core.settings import BACKEND_DIR, Settings

CODES = frozenset({"alpha-1", "bravo-2"})


def test_reads_the_names_used_in_env_example(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "DATABASE_URL=sqlite:///./data/interviewer.db\n"
        "FRONTEND_ORIGIN=http://localhost:5173\n"
        "ACCESS_CODES=alpha-1, bravo-2,\n"
        "LLM_MODEL=\n"  # empty: keep the default
        "OPENAI_API_KEY=not-used-here\n"  # other parts of the app's keys are ignored
    )
    settings = Settings(_env_file=env)
    assert settings.frontend_origin == "http://localhost:5173"
    assert settings.access_codes == CODES
    assert settings.llm_model == "gpt-6-luna"
    # Compare the decoded path: on Windows the URL string percent-encodes "C:" and backslashes.
    assert make_url(settings.database_url).database == str(BACKEND_DIR / "data" / "interviewer.db")


def test_environment_variables_win_over_env_file(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("FRONTEND_ORIGIN=http://from-file\n")
    monkeypatch.setenv("FRONTEND_ORIGIN", "http://from-env")
    assert Settings(_env_file=env).frontend_origin == "http://from-env"


def test_access_codes_map_to_opaque_student_ids():
    first = student_for_code("alpha-1", CODES)
    assert first is not None and "alpha" not in first and len(first) == 32
    assert student_for_code("alpha-1", CODES) == first  # same code, same student
    assert student_for_code("bravo-2", CODES) != first
    assert student_for_code("charlie-3", CODES) is None
    assert student_for_code("", CODES) is None
    assert student_for_code("alpha-1", frozenset()) is None
