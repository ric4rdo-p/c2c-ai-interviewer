from app.feedback.quote_check import verify_quotes
from app.storage.records import DimensionScore, Evidence, Feedback, Turn
from tests.factories import NOW, make_session


def test_drops_quotes_not_in_the_transcript():
    session = make_session()
    session.turns.append(Turn(kind="question", text="Q?", asked_at=NOW, answer="I used a set."))
    real = Evidence(quote="used a set", turn_index=0)
    invented = Evidence(quote="used a hash map", turn_index=0)
    wrong_turn = Evidence(quote="used a set", turn_index=5)
    feedback = Feedback(
        dimensions=[
            DimensionScore(dimension="d", level="solid", evidence=[real, invented, wrong_turn])
        ]
    )
    assert verify_quotes(feedback, session).dimensions[0].evidence == [real]
