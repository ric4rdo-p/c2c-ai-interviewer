"""Question bank loading and selection. Plug-in point owned by the question bank task."""

import json
import random
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.core.settings import Settings
from app.storage.records import Session

Bank = dict[str, list["Question"]]


class Question(BaseModel):
    id: str
    text: str
    category: str
    difficulty: Literal["E", "M", "S"]


def load_bank(path: Path) -> Bank:
    """Questions grouped by category (behavioral, technical)."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {category: [Question(**q) for q in qs] for category, qs in raw["categories"].items()}


def pick_question(session: Session, bank: Bank, settings: Settings) -> Question | None:
    """Next question in the session's plan, or None when the plan is done.

    Picks at random among the category's unasked questions, so students don't all get the same
    set. The choice is seeded by the session, so it is repeatable. If a category has run out,
    the next category in the plan is used instead of ending the interview early.
    """
    asked = [t for t in session.turns if t.kind == "question"]
    asked_ids = {t.question_id for t in asked}
    for category in settings.question_plan[len(asked) :]:
        unasked = [q for q in bank.get(category, []) if q.id not in asked_ids]
        if unasked:
            return random.Random(f"{session.session_id}:{len(asked)}").choice(unasked)
    return None
