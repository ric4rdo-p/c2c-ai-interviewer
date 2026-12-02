from app.interview.plan import InterviewPlan
from app.interview.questions import Question, pick_question, resume_question
from app.storage.records import Turn
from tests.factories import NOW, make_session


def q(qid: str, category: str) -> Question:
    return Question(id=qid, text=f"question {qid}?", category=category, difficulty="E")


BANK = {
    "behavioral": [q("b1", "behavioral")],
    "technical": [q(f"t{i}", "technical") for i in range(1, 6)],
}


def ask(session, question):
    session.turns.append(Turn(kind="question", question_id=question.id, text="?", asked_at=NOW))


def test_empty_category_moves_on_instead_of_ending():
    settings = InterviewPlan(question_plan=("behavioral", "behavioral", "technical"))
    session = make_session()
    ask(session, pick_question(session, BANK, settings))  # the only behavioral question
    second = pick_question(session, BANK, settings)
    assert second is not None and second.category == "technical"
    ask(session, second)
    assert pick_question(session, BANK, settings) is None


def test_plan_done_returns_none():
    settings = InterviewPlan(question_plan=("behavioral",))
    session = make_session()
    ask(session, pick_question(session, BANK, settings))
    assert pick_question(session, BANK, settings) is None


def test_students_get_the_same_ordered_demo_questions():
    settings = InterviewPlan(question_plan=("technical",))
    picks = {pick_question(make_session(f"s{i}"), BANK, settings).id for i in range(30)}
    assert picks == {"t1"}
    assert pick_question(make_session("s1"), BANK, settings) == pick_question(
        make_session("s1"), BANK, settings
    )


def test_never_repeats_a_question():
    settings = InterviewPlan(question_plan=("technical",) * 5)
    session = make_session()
    for _ in range(5):
        ask(session, pick_question(session, BANK, settings))
    ids = [t.question_id for t in session.turns]
    assert sorted(ids) == ["t1", "t2", "t3", "t4", "t5"]


def test_resume_project_name_excludes_wrapped_bullet_and_subtitle():
    text = """Projects
Orchard - Soil Monitoring Drone | Demo Video
• Connected sensors to a map and cloud
infrastructure, and a dashboard for tracking readings
with automated tests
Community Challenge Winner: Orchard Notes - Best Prototype | Source
Independent Research | Report
"""
    prompts = {"named_project": "What did you decide while working on {detail}?"}
    assert {resume_question(text, str(seed), prompts) for seed in range(30)} == {
        "What did you decide while working on Orchard?",
        "What did you decide while working on Orchard Notes?",
    }
