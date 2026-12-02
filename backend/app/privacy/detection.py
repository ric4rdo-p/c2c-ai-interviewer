"""Finds PII spans in text: Presidio with spaCy's large English model, plus custom rules.

The rules were tuned on fake resumes (tests/privacy/fixtures). Every rule here exists because
the model alone missed something in those tests. Any change needs a test case that shows why.

Two kinds of text are handled. A "resume" gets the resume-layout rules too: a Title-Case line
near the top is taken as the student's name, and name matches ignore case (resumes often put
names in ALL CAPS). An interview "answer" is ordinary prose, where those rules would wipe out
normal words, so neither applies there.
"""

import re
from functools import cache
from pathlib import Path
from typing import Literal

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpEngineProvider

from app.core.settings import BACKEND_DIR

TextKind = Literal["answer", "resume"]
ALLOW_LIST_PATH = BACKEND_DIR / "content" / "redaction_allow_list.txt"
SPACY_MODEL = "en_core_web_lg"
ENTITIES = [
    "PERSON",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "LOCATION",
    "URL",
    "SCHOOL",
    "ADDRESS",
    "URL_HANDLE",
    "DATE_OF_BIRTH",
    "ID_NUMBER",
    "ZIP",
]
TITLES = {"mr", "ms", "mrs", "dr", "prof"}
HEADING_WORDS = {
    "education", "experience", "skills", "projects", "summary", "objective", "contact",
    "activities", "personal", "references", "reference", "work", "technical", "awards",
    "coursework", "volunteer", "leadership", "interests", "profile", "certifications", "clubs",
    "honors",
}  # fmt: skip
NAME_PARTICLES = {"de", "la", "del", "van", "von", "al", "el", "da", "di"}
NAME_THEN_CONTACT = re.compile(
    r"\s*((?:[A-ZÀ-Ý][\w'\-]*)(?: (?:[A-ZÀ-Ý][\w'\-]*|de|la|del|van|von|al|el))*)"
    r"\s*[|•–-]\s*[^\n]*@"
)
HEADER_WORD = re.compile(r"[A-Za-zÀ-ÿ'.\-]+")
NAME_PART = re.compile(r"[^\W\d_][\w'\-]{2,}")
LIST_SEPARATOR = re.compile(r"[,;|\n]+")
GPA = re.compile(r"\d\.\d{1,3}\s*/\s*\d(?:\.\d{1,3})?")  # "3.92 / 4.00", "4.6/5"


@cache
def allow_list() -> frozenset[str]:
    """Lowercased tech terms that are never PII."""
    return frozenset(_read_terms(ALLOW_LIST_PATH))


def _read_terms(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [s.strip().lower() for s in lines if s.strip() and not s.strip().startswith("#")]


def _rule(entity: str, regexes: list[str], score: float = 0.85) -> PatternRecognizer:
    patterns = [Pattern(f"{entity}_{i}", r, score) for i, r in enumerate(regexes)]
    # Presidio ignores case by default, which turns "[A-Z][a-z]+" into "any word": "a teammate
    # and I" redacted "and". Rules here are case-sensitive; a rule that needs otherwise says (?i).
    return PatternRecognizer(
        supported_entity=entity, patterns=patterns, global_regex_flags=re.MULTILINE | re.DOTALL
    )


def custom_recognizers() -> list[PatternRecognizer]:
    street = r"(?:St|Street|Dr|Drive|Ln|Lane|Ave|Avenue|Blvd|Rd|Road|Way|Ct|Court|Trail|Cir)"
    labeled_person = r"[A-Z][^\n,|]+"
    return [
        _rule(
            "SCHOOL",
            [
                r"\b(?:[A-Z][A-Za-z'\-]+ ){1,3}(?i:High School|Academy|Preparatory)\b",
                r"\b(?:[A-Z][A-Za-z'\-]+ ){1,3}(?:HS|H\.S\.)(?=\W)",
                r"\b(?:[A-Z][A-Za-z'\-]+ ){1,3}(?i:High)\b",
            ],
        ),
        _rule("ADDRESS", [rf"\b\d{{2,5}} (?:[A-Z][A-Za-z'\-]+ ){{1,3}}{street}\b"]),
        # Looser than Presidio's built-in email check, which drops addresses whose domain was
        # cut off by a line wrap, and which downloads a domain list from the internet.
        _rule("EMAIL_ADDRESS", [r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*"], 0.8),
        _rule(
            "EMAIL_ADDRESS",
            [
                r"[A-Za-z0-9._%+\-]+\s?[\[(]\s?at\s?[\])]\s?[A-Za-z0-9\-]+"
                r"(?:\s?[\[(]\s?dot\s?[\])]\s?[A-Za-z0-9\-]+)+"
            ],
        ),
        _rule("URL_HANDLE", [r"(?:github\.com|linkedin\.com/in)/[A-Za-z0-9_\-]+"]),
        _rule("DATE_OF_BIRTH", [r"\b\d{1,2}/\d{1,2}/(?:19|20)\d{2}\b"]),
        _rule("ID_NUMBER", [r"(?i)\b(?:student )?id(?: number| no\.?)?(?: is)?[:#]?\s*\d{5,10}\b"]),
        _rule("ZIP", [r"(?<=[A-Z]{2} )\d{5}(?:-\d{4})?\b"]),
        _rule(
            "PERSON",
            [
                r"\b(?:Mr|Ms|Mrs|Dr|Prof)\.? [A-Z][A-Za-z'\-]+",
                r"(?<=(?i:teammate) )[A-Z][A-Za-z'\-]+",
                r"(?<=(?i:partner) )[A-Z][A-Za-z'\-]+",
                r"(?<=(?i:mentor) )[A-Z][A-Za-z'\-]+",
                # "My name is Will": the model misses short names that are also words.
                r"(?<=\b(?i:name is) )[A-Z][A-Za-z'\-]+(?: [A-Z][A-Za-z'\-]+)?",
                rf"(?<=(?i:Guardian): ){labeled_person}",
                rf"(?<=(?i:Parent): ){labeled_person}",
                rf"(?<=(?i:Emergency contact): ){labeled_person}",
            ],
        ),
    ]


@cache
def analyzer() -> AnalyzerEngine:
    """Built once per process. Loading the spaCy model takes a few seconds."""
    nlp = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": SPACY_MODEL}],
        }
    ).create_engine()
    engine = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])
    engine.registry.remove_recognizer("EmailRecognizer")
    for recognizer in custom_recognizers():
        engine.registry.add_recognizer(recognizer)
    return engine


def header_names(text: str) -> list[RecognizerResult]:
    """Resumes only. Names the model tends to miss: a 'Name | email' line, or a name-only line
    near the top."""
    found: list[RecognizerResult] = []
    pos = non_blank = 0
    for line in text.split("\n"):
        start, pos = pos, pos + len(line) + 1
        stripped = line.strip()
        if not stripped:
            continue
        non_blank += 1
        match = NAME_THEN_CONTACT.match(line)
        if match and len(match.group(1).split()) >= 2:
            found.append(
                RecognizerResult("PERSON", start + match.start(1), start + match.end(1), 0.7)
            )
        if non_blank <= 8 and _looks_like_name_line(stripped):
            begin = start + line.index(stripped)
            found.append(RecognizerResult("PERSON", begin, begin + len(stripped), 0.7))
    return found


def _looks_like_name_line(line: str) -> bool:
    words = line.split()
    return (
        2 <= len(words) <= 4
        and all(HEADER_WORD.fullmatch(w) for w in words)
        and not any(w.lower().strip(".") in HEADING_WORDS for w in words)
        and all(w[0].isupper() or w.lower() in NAME_PARTICLES for w in words)
    )


def is_allowed(span_text: str) -> bool:
    """True when every comma- or line-separated piece is an allowed term or a section heading,
    e.g. "Docker", "C++, Flask" or "Node.js\\nActivities"."""
    pieces = [p.strip(" .:()").lower() for p in LIST_SEPARATOR.split(span_text)]
    pieces = [p for p in pieces if p]
    return bool(pieces) and all(p in allow_list() or p in HEADING_WORDS for p in pieces)


def other_mentions(
    text: str, people: list[RecognizerResult], *, ignore_case: bool
) -> list[RecognizerResult]:
    """Once a person is found anywhere, every other mention of their name parts.

    With ignore_case off, only the same spelling or ALL CAPS counts, so finding the name "Will"
    doesn't remove the word "will"."""
    parts = {
        part
        for r in people
        if r.entity_type == "PERSON" and r.score >= 0.6
        for part in NAME_PART.findall(text[r.start : r.end])
        if part.lower() not in TITLES and not is_allowed(part)
    }
    return [
        RecognizerResult("PERSON", m.start(), m.end(), 0.6)
        for part in parts
        for m in re.finditer(rf"(?<!\w){re.escape(part)}(?!\w)", text, flags=re.IGNORECASE)
        if ignore_case or m.group() in (part, part.upper())
    ]


def find_pii(text: str, kind: TextKind) -> list[RecognizerResult]:
    found = analyzer().analyze(text=text, language="en", entities=ENTITIES)
    if kind == "resume":
        found += header_names(text)
    found = [
        r
        for r in found
        if not is_allowed(text[r.start : r.end])
        and not is_misread(r.entity_type, text[r.start : r.end])
    ]
    return found + other_mentions(text, found, ignore_case=kind == "resume")


def is_misread(entity: str, span_text: str) -> bool:
    """Spans the models get wrong on resumes. Dropped before name parts spread, so a date
    tagged as a name doesn't also remove every "Jun" and "Aug" on the page."""
    if entity == "PERSON":
        return any(c.isdigit() for c in span_text)  # "Jun 2026 - Aug 2026"; names have no digits
    if entity == "PHONE_NUMBER":
        digits = sum(c.isdigit() for c in span_text)
        return digits < 7 or bool(GPA.fullmatch(span_text.strip()))  # "3.92 / 4.00"
    return False
