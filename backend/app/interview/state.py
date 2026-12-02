"""Session state machine. A session is always in exactly one state."""

from app.storage.records import State

ALLOWED: dict[State, set[State]] = {
    State.CREATED: {State.IN_PROGRESS},
    State.IN_PROGRESS: {State.AWAITING_FEEDBACK},
    State.AWAITING_FEEDBACK: {State.SCORING},
    # Back to awaiting_feedback if scoring fails or was abandoned, so it can be retried.
    State.SCORING: {State.COMPLETE, State.AWAITING_FEEDBACK},
    State.COMPLETE: {State.SCORING},  # explicit retry of missing scores only
}


class InvalidTransition(Exception):
    def __init__(self, current: State, new: State):
        super().__init__(f"cannot move from {current.value} to {new.value}")


def transition(current: State, new: State) -> State:
    """Return `new` if the move is allowed, otherwise raise InvalidTransition."""
    if new not in ALLOWED[current]:
        raise InvalidTransition(current, new)
    return new
