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


def test_one_observed_strength_on_a_follow_up_earns_a_glow():
    session = interview(["question", "follow_up", "question", "question"])
    session.feedback.coaching = [coaching(1)]
    glows, _ = highlights(session)
    assert len(glows) == 1 and "communication" in glows[0].text
    assert glows[0].turn_index == 1 and glows[0].quote == "My example 1"


def test_specific_glows_beat_rubric_labels_and_can_come_from_developing_answers():
    session = interview(["question", "follow_up", "question"])
    notes = [coaching(i) for i in range(3)]
    for note, text in zip(
        notes, ["You named a test.", "You added a detail.", "You explained a choice."], strict=True
    ):
        note.strengths.clear()
        note.glow = text
        note.glow_quote = session.turns[note.turn_index].answer
    session.feedback.coaching = notes
    glows, _ = highlights(session)
    assert [(g.turn_index, g.text) for g in glows] == [(0, notes[0].glow), (2, notes[2].glow)]


def test_unverified_evidence_gives_participation_credit_only():
    session = interview(["question"])
    session.feedback.coaching = [coaching(0)]
    item = session.feedback.coaching[0]
    item.glow, item.glow_quote = "You tested it.", "invented quote"
    item.strengths["communication"] = "invented quote"
    glows, _ = highlights(session)
    assert len(glows) == 1 and "answering an interview question" in glows[0].text
    assert glows[0].quote is None
    session.turns[0].answer = None
    assert highlights(session) == ([], [])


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
    assert len(glows) == 1 and glows[0].turn_index == 0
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
    assert highlights(session)[0][0].quote == "My example 0"
