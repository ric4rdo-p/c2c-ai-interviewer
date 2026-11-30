import itertools

import pytest

from app.interview.state import ALLOWED, InvalidTransition, transition
from app.storage.records import State

PAIRS = list(itertools.product(State, State))


@pytest.mark.parametrize("current,new", [(a, b) for a, b in PAIRS if b in ALLOWED[a]])
def test_allowed_transitions(current, new):
    assert transition(current, new) == new


@pytest.mark.parametrize("current,new", [(a, b) for a, b in PAIRS if b not in ALLOWED[a]])
def test_blocked_transitions(current, new):
    with pytest.raises(InvalidTransition):
        transition(current, new)


def test_terminal_states_have_no_exits():
    assert ALLOWED[State.COMPLETE] == set()
    assert ALLOWED[State.EXPIRED] == set()


def test_happy_path():
    s = State.CREATED
    for nxt in (State.IN_PROGRESS, State.AWAITING_FEEDBACK, State.COMPLETE):
        s = transition(s, nxt)
    assert s == State.COMPLETE
