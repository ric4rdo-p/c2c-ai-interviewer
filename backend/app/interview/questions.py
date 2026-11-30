"""Question bank loading and selection. Plug-in point owned by the question bank task."""

import json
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
    """Questions grouped by category (behavioral, technical, front_end, back_end, ml)."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {category: [Question(**q) for q in qs] for category, qs in raw["categories"].items()}


def pick_question(session: Session, bank: Bank, settings: Settings) -> Question | None:
    """Next unasked question in the session's plan, or None when the plan is done."""
    asked = [t for t in session.turns if t.kind == "question"]
    if len(asked) >= len(settings.question_plan):
        return None
    category = settings.question_plan[len(asked)]
    category = session.track if category == "track" else category
    asked_ids = {t.question_id for t in asked}
    return next((q for q in bank.get(category, []) if q.id not in asked_ids), None)
