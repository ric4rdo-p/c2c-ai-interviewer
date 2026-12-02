from sqlalchemy.engine import make_url

from app.core.settings import BACKEND_DIR, Settings


def test_reads_the_names_used_in_env_example(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "DATABASE_URL=sqlite:///./data/interviewer.db\n"
        "FRONTEND_ORIGIN=http://localhost:5173\n"
        "LLM_MODEL=\n"  # empty: keep the default
        "OPENAI_API_KEY=not-used-here\n"  # other parts of the app's keys are ignored
    )
    settings = Settings(_env_file=env)
    assert settings.frontend_origin == "http://localhost:5173"
    # Compare the decoded path: on Windows the URL string percent-encodes "C:" and backslashes.
    assert make_url(settings.database_url).database == str(BACKEND_DIR / "data" / "interviewer.db")


def test_environment_variables_win_over_env_file(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("FRONTEND_ORIGIN=http://from-file\n")
    monkeypatch.setenv("FRONTEND_ORIGIN", "http://from-env")
    assert Settings(_env_file=env).frontend_origin == "http://from-env"
