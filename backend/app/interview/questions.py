"""Question bank loading and selection. Plug-in point owned by the question bank task."""

import json
from collections import Counter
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
    transition: str = ""
    story_question: bool = True
    resume_prompts: dict[str, str] = {}


def load_bank(path: Path) -> Bank:
    """Questions grouped by category (behavioral, technical)."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {category: [Question(**q) for q in qs] for category, qs in raw["categories"].items()}


def pick_question(session: Session, bank: Bank, settings: Settings) -> Question | None:
    """Next question in the session's plan, or None when the plan is done.

    Uses bank order so the demo has a predictable sequence. If a category has run out,
    the next category in the plan is used instead of ending the interview early.
    """
    asked = [t for t in session.turns if t.kind == "question"]
    asked_ids = {t.question_id for t in asked}
    if len(asked) >= len(settings.question_plan):
        return None
    consumed = Counter(
        category for category, questions in bank.items() for q in questions if q.id in asked_ids
    )
    for category in settings.question_plan:
        if consumed[category]:
            consumed[category] -= 1
            continue
        unasked = [q for q in bank.get(category, []) if q.id not in asked_ids]
        if unasked:
            return unasked[0]
    return None
