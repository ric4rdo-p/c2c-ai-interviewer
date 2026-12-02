from app.feedback.highlights import highlights
from app.storage.records import AnswerCoaching, DimensionScore, Evidence, Feedback, Turn
from tests.factories import NOW, make_session


def interview(kinds):
    session = make_session()
    session.turns = [
        Turn(kind=kind, asked_at=NOW, text=f"Question {i}?", answer=f"My example {i}")
        for i, kind in enumerate(kinds)
    ]
    session.feedback = Feedback(dimensions=[])
    return session


def coaching(index, grow="Explain your reasoning.", *, gap=False):
    return AnswerCoaching(
        turn_index=index,
        strengths={"communication": f"My example {index}"},
        grow=grow,
        has_gap=gap,
    )


def test_glow_requires_verified_evidence_on_four_out_of_five_questions():
    session = interview(["question"] * 5)
    session.feedback.coaching = [coaching(i) for i in range(4)]
    glows, _ = highlights(session)
    assert len(glows) == 1 and "4 of 5" in glows[0].text
    assert glows[0].quote == session.turns[glows[0].turn_index].answer
    session.feedback.coaching[0].strengths["communication"] = "not in answer"
    assert highlights(session)[0] == []


def test_follow_ups_do_not_inflate_glows_or_duplicate_grows():
    session = interview(["question", "follow_up", "follow_up", "question", "question"])
    session.feedback.coaching = [
        coaching(0),
        coaching(1),
        coaching(2, "Describe the result.", gap=True),
        coaching(3, "Describe the result."),
        coaching(4, "Explain your choice."),
    ]
    session.feedback.coaching[-1].strengths.clear()
    glows, grows = highlights(session)
    assert glows == []
    assert [(g.turn_index, g.text) for g in grows] == [
        (2, "Describe the result."),
        (4, "Explain your choice."),
    ]


def test_legacy_feedback_and_short_interviews():
    session = interview(["question"] * 3)
    dimension = DimensionScore(
        dimension="communication",
        level="strong",
        evidence=[Evidence(quote=f"My example {i}", turn_index=i) for i in range(3)],
    )
    session.feedback = Feedback(dimensions=[dimension])
    assert len(highlights(session)[0]) == 1
    session.turns.pop()
    assert highlights(session) == ([], [])
