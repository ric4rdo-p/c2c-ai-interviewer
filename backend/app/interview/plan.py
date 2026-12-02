"""Versioned settings shared by the interview and the single-answer evaluation console."""

from dataclasses import dataclass

INTERVIEW_MODEL = "gpt-6-luna"


@dataclass(frozen=True)
class InterviewPlan:
    question_plan: tuple[str, ...] = ("behavioral", "behavioral", "technical")
    max_follow_ups: int = 1
    max_turns: int = 6


DEMO_PLAN = InterviewPlan()
