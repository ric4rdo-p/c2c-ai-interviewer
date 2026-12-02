"""Redaction tests. All data is fake: the resumes in fixtures/ were generated with Faker.

Each fixture set has an answer key listing every PII item in each resume (with every form it
appears in) and tech terms that must survive. A PII item counts as caught only if none of its
forms is left anywhere in the output.
"""

import json
import logging
import re
from pathlib import Path

import pytest
from presidio_analyzer import RecognizerResult

from app.privacy import redaction
from app.privacy.detection import allow_list, is_allowed
from app.privacy.redaction import WITHHELD, redact, replace_spans

FIXTURES = Path(__file__).parent / "fixtures" / "resumes"
RESUME_SETS = sorted(p.name for p in FIXTURES.iterdir() if p.is_dir())
# Languages that are also common names. They are left off the allow-list on purpose, so a
# person with that name is never let through, which means the language gets redacted too.
NAME_LIKE_TERMS = {
    "Ada", "BERT", "Black", "Cassandra", "Claude", "Crystal", "Ember", "Gatsby", "Jenkins",
    "Julia", "Kafka", "Lua", "Maya", "Pascal", "Perl", "Phoenix", "Ruby", "Sinatra", "Swift",
    "Tesla",
}  # fmt: skip


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def leaked(item: dict, output: str) -> bool:
    """True if any form of the PII item is still in the redacted output."""
    digits = re.sub(r"\D", "", output)
    for form in map(flat, item["tokens"]):
        if item["type"] == "PHONE":
            found = re.sub(r"\D", "", form)[-7:] in digits
        elif item["type"] in ("EMAIL", "URL_HANDLE"):
            found = form.split("@")[0].lower() in flat(output).lower()
        else:
            found = re.search(rf"(?<![A-Za-z]){re.escape(form)}(?![A-Za-z])", flat(output))
        if found:
            return True
    return False


def load_set(name: str) -> list[tuple[str, dict, str]]:
    key = json.loads((FIXTURES / name / "answer_key.json").read_text(encoding="utf-8"))
    return [
        (rid, entry, (FIXTURES / name / "text" / f"{rid}.txt").read_text(encoding="utf-8"))
        for rid, entry in key.items()
    ]


@pytest.mark.parametrize("name", RESUME_SETS)
def test_every_pii_item_in_fake_resumes_is_redacted(name):
    leaks = []
    for rid, entry, text in load_set(name):
        result = redact(text, kind="resume")
        assert result.status == "ok"
        leaks += [(rid, p["type"], p["value"]) for p in entry["pii"] if leaked(p, result.text)]
    assert leaks == []


@pytest.mark.parametrize("name", RESUME_SETS)
def test_tech_terms_in_fake_resumes_survive(name):
    lost = set()
    for _, entry, text in load_set(name):
        output = flat(redact(text, kind="resume").text)
        lost |= {term for term in entry["keep"] if flat(term) not in output}
    assert lost <= NAME_LIKE_TERMS


@pytest.mark.parametrize(
    ("answer", "must_go", "must_stay"),
    [
        (
            "My name is Priya Raman and I'm a junior at Westlake High School in Austin.",
            ["Priya", "Raman", "Westlake"],
            ["My name is"],
        ),
        (
            "You can email me at jordan.lee22@gmail.com or call 512-555-0147.",
            ["jordan.lee22", "555-0147"],
            ["email me"],
        ),
        (
            "I built the backend with SQLAlchemy, asyncio and Docker, then set up GitHub Actions.",
            [],
            ["SQLAlchemy", "asyncio", "Docker", "GitHub Actions"],
        ),
        (
            "My teammate Marcus handled the frontend in React while I wrote the Flask API.",
            ["Marcus"],
            ["React", "Flask API"],
        ),
        ("I live at 4410 Oak Hollow Dr, Austin, TX 78745.", ["4410 Oak Hollow", "78745"], []),
        ("my name is jordan lee and i go to anderson high", ["jordan", "lee", "anderson"], []),
        (
            "Hi, I'm Jordan. Jordan is my first name, and my mentor Dr. Okafor helped me.",
            ["Jordan", "Okafor"],
            ["first name"],
        ),
        (
            "My student ID is 4829173 and my birthday is 04/12/2009.",
            ["4829173", "04/12/2009"],
            [],
        ),
        (
            "Ms. Alvarez, my computer science teacher, suggested I learn JavaScript.",
            ["Alvarez"],
            ["JavaScript"],
        ),
        ("I used Python and Pandas to analyze air quality data.", [], ["Python", "Pandas"]),
        ("I want to work at Google or Microsoft someday.", [], ["Google", "Microsoft"]),
        (
            "I deployed it on Vercel with Supabase, wrote tests in Playwright, and tracked work "
            "in Trello. My partner Keisha built the Godot prototype.",
            ["Keisha"],
            ["Vercel", "Supabase", "Playwright", "Trello", "Godot"],
        ),
        (
            "In FIRST Robotics I programmed the robot in Java and trained a YOLO model with "
            "PyTorch on a Raspberry Pi, using Terraform and Grafana for our dashboard.",
            [],
            ["Java", "YOLO", "PyTorch", "Raspberry Pi", "Terraform", "Grafana"],
        ),
        (
            # Rules are case-sensitive: an ordinary word after "teammate" or "mentor" stays.
            "On a group project a teammate and I disagreed, so my mentor told us to compromise.",
            [],
            ["a teammate and I disagreed", "mentor told us"],
        ),
        (
            "My teammate Jenkins set up the pipeline while I wrote the Streamlit app.",
            ["Jenkins"],
            ["Streamlit"],
        ),
    ],
)
def test_fake_interview_answers(answer, must_go, must_stay):
    result = redact(answer, kind="answer")
    assert result.status == "ok"
    for text in must_go:
        assert text.lower() not in result.text.lower()
    for text in must_stay:
        assert text in result.text


def test_resume_layout_rules_do_not_touch_answers():
    # A Title-Case first line looks like a resume header name, but in an answer it is not one.
    answer = "Machine Learning Club\nIn the machine learning club we ran workshops."
    assert redact(answer, kind="answer").text == answer
    assert "<PERSON>" in redact(answer, kind="resume").text


def test_a_name_that_is_also_a_word_only_goes_where_it_is_the_name():
    result = redact("My name is Will. I will build it and WILL ship it.", kind="answer")
    assert result.text == "My name is <PERSON>. I will build it and <PERSON> ship it."


def test_resume_names_match_any_case():
    result = redact("Priya Raman\nPython, Git\n\nPRIYA RAMAN built a site.", kind="resume")
    assert "Priya" not in result.text and "PRIYA" not in result.text


def test_failure_withholds_text_and_logs_no_text(monkeypatch, caplog):
    def broken(text: str, kind: str) -> list:
        raise RuntimeError(f"could not process {text}")

    monkeypatch.setattr(redaction, "find_pii", broken)
    with caplog.at_level(logging.ERROR):
        result = redact("My name is Priya Raman", kind="answer")
    assert result.status == "uncertain"
    assert result.text == WITHHELD
    assert "Priya" not in caplog.text


def test_overlapping_spans_are_merged_so_nothing_leaks():
    text = "Contact Priya Raman-Lopez today"
    spans = [
        RecognizerResult("PERSON", 8, 19, 0.85),  # "Priya Raman"
        RecognizerResult("PERSON", 14, 25, 0.6),  # "Raman-Lopez", sticks out past the first
    ]
    assert replace_spans(text, spans) == "Contact <PERSON> today"


def test_labels_use_short_names():
    text = "a@b.co 555-0100"
    spans = [
        RecognizerResult("EMAIL_ADDRESS", 0, 6, 1.0),
        RecognizerResult("PHONE_NUMBER", 7, 15, 1.0),
    ]
    assert replace_spans(text, spans) == "<EMAIL> <PHONE>"


@pytest.mark.parametrize(
    ("span", "allowed"),
    [
        ("Docker", True),
        ("docker", True),
        ("C++, Flask", True),
        ("Node.js\nActivities", True),
        ("Priya", False),
        ("Docker Priya", False),
        ("", False),
    ],
)
def test_is_allowed(span, allowed):
    assert is_allowed(span) is allowed


def test_allow_list_leaves_out_name_like_terms():
    assert not {t.lower() for t in NAME_LIKE_TERMS} & allow_list()


def test_gpas_and_date_ranges_are_not_mistaken_for_phones_or_names():
    text = (
        "Maya Okonkwo\nAustin, TX | (512) 555-0147\nEDUCATION\nGPA: 3.92 / 4.00 (unweighted)\n"
        "Summer Coding Fellow, Code2College | Jun 2026 - Aug 2026\n"
        "Peer Tutor | Sep 2025 - Present\nGPA 4.6/5.0"
    )
    result = redact(text, kind="resume").text
    for kept in ["3.92 / 4.00", "Jun 2026 - Aug 2026", "Sep 2025 - Present", "4.6/5.0"]:
        assert kept in result
    assert "555-0147" not in result and "Okonkwo" not in result
