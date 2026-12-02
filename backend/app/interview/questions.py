"""Question bank loading and selection. Plug-in point owned by the question bank task."""

import json
import random
import re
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
    practice_tip: str = ""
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


def resume_question(text: str, seed: str, prompts: dict[str, str]) -> str | None:
    """Pick a redacted project title or accomplishment, stable on retries of one interview."""
    titles, roles, actions, skills = [], [], [], []
    section = ""
    for line in text.splitlines():
        line = line.strip()
        heading = line.rstrip(":").lower()
        if heading in (
            "projects",
            "personal projects",
            "selected projects",
            "academic projects",
            "professional experience",
            "volunteer experience",
            "employment",
            "research",
            "experience",
            "work experience",
            "skills",
            "technical skills",
            "activities",
            "education",
            "contact",
            "references",
        ):
            section = heading
            continue
        if line.isupper() and line.replace(" ", "").isalpha() and len(line) > 4:
            section = ""
            continue
        if not line or len(line) > 180:
            continue
        bullet = line.lstrip("•*-� ").strip()
        detail = bullet.split("|", 1)[0].strip()
        if section.endswith("projects"):
            # An award prefix may introduce the project heading, e.g. "Hackathon Winner: Orchard".
            detail = re.sub(r"(?i)^[^:]{1,50}\bwinner:\s*", "", detail)
        if any(mark in detail for mark in "<>@:/") or not any(c.isalpha() for c in detail):
            continue
        if re.match(
            r"(?i)^(built|created|designed|developed|implemented|led|organized|mentored|"
            r"trained|tutored|cleaned|analyzed|wrote|automated|tested|volunteered|coordinated)\b",
            detail,
        ):
            actions.append(detail.rstrip("."))
        elif (
            section.endswith("projects")
            and bullet == line
            and detail[0].isupper()
            and not re.search(r"[,;!?]|\.$", detail)
            and (
                "|" in line
                or all(
                    word[:1].isupper()
                    or word in {"a", "an", "the", "for", "of", "and", "to", "in", "-", "–"}
                    for word in detail.split()
                )
            )
            and 2 <= len(detail) <= 65
            and len(detail.split()) <= 8
        ):
            # Resume headings commonly put a description after the project name.
            title = re.split(r"\s+[-–—]\s+", detail, maxsplit=1)[0].strip()
            if title.casefold() not in {
                "independent research",
                "capstone project",
                "personal project",
            }:
                titles.append(title)
        elif (
            (section.endswith("experience") or section in ("research", "employment"))
            and bullet == line
            and detail[0].isupper()
            and not re.search(r"[,;!?]|\.$", detail)
            and len(detail.split()) <= 10
        ):
            roles.append(detail)
        elif section.endswith("skills"):
            skills.extend(s.strip() for s in detail.split(",") if 1 < len(s.strip()) <= 30)
    rng = random.Random(seed)
    for key, candidates in (
        ("named_project", titles),
        ("named_role", roles),
        ("achievement", actions),
        ("named_skill", skills),
    ):
        if candidates and key in prompts:
            return prompts[key].format(detail=rng.choice(candidates))
    return None
