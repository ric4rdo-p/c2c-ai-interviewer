# 0005: PII redaction (Presidio + spaCy + custom rules)

- **Status:** Accepted
- **Date recorded:** 2026-11-30

## Context

Students are minors. No student PII may reach any AI tool, and the tool itself must verify this. That holds even though resume consent comes from HireWheel. Resumes and transcripts must be redacted before every LLM call. The redactor must be free, run locally, and be verifiable.

## Decision

Use **Microsoft Presidio** with the **large spaCy model (`en_core_web_lg`)** and **custom rules**.

- **Presidio** is a free Python library that runs several detectors and combines their results.
- **spaCy large** is a pretrained model that finds names and places.
- **Custom rules** are patterns written as code. They cover what the first two miss: schools and their abbreviations, street addresses, ZIP codes, dates of birth, student IDs, obfuscated emails (e.g., "name [at] gmail [dot] com"), and names in headers or guardian lines. They also include an allow-list of tech terms (Python, Git, Django, Julia, Ada, etc.) so these aren't redacted as people.

The pipeline:

1. Load the analyzer once at startup.
2. Detect PII.
3. Redact every other occurrence of any name that was found.
4. Replace each span with a typed placeholder such as `<PERSON>` or `<EMAIL>`.
5. Re-scan the output to verify nothing removed is still there.
6. Return the redacted text with a status of `ok` or `uncertain`.

Everything runs in the backend process. Nothing is trained, and nothing goes over the network.

### How it was tested

180 fake resumes were generated as real PDFs, and their text was extracted so the tests saw realistic extraction quirks. There were three sets:

- **Tuning set:** 40 resumes.
- **Holdout set:** 80 resumes with new invented people.
- **Messy set:** 60 harder resumes, 660 labeled PII items. It includes accented and hyphenated names, ALL CAPS names, obfuscated emails, unusual phone formats, school abbreviations, dates of birth, student IDs, guardian names, name-like tech terms, and multi-page PDFs.

| Setup | PII caught (messy set) | Non-PII kept | Time per resume | Memory |
| --- | --- | --- | --- | --- |
| Regex only | 24% | 100% | 31 ms | ~210 MB |
| Presidio + small spaCy | 47% | 72% | 30 ms | ~210 MB |
| Presidio + large spaCy | 50% | 92% | 30 ms | ~880 MB |
| **Presidio + large spaCy + custom rules** | **100%** | **99.9%** | **32 ms** | **~880 MB** |
| bert + custom rules | 99.5–100% | 99.4% | 107 ms | ~920 MB |
| distilbert + custom rules | 99.5–100% | 99.9% | 74 ms | ~750 MB |
| pii-detector + custom rules | 99.5–100% | 99.0% | 719 ms | ~990 MB |

The chosen setup caught 100% of PII on all three sets.

## Alternatives considered

- **Regex only:** rejected. It can't find names, schools, or addresses. (Its patterns are still part of the chosen setup.)
- **Presidio with small spaCy:** rejected. It misses more names and wrongly redacts many skills and project names.
- **Presidio with large spaCy, no custom rules:** rejected. It misses most schools, addresses, dates of birth, IDs, and ZIP codes.
- **Hugging Face models (bert-base-NER, distilbert-NER, pii-detector) with custom rules:** not chosen. They were no more accurate, and they're slower and need PyTorch. distilbert is the fallback if hosting can't fit spaCy large's memory.
- **Cloud PII services (AWS Comprehend, Google DLP):** excluded without testing. They cost money and send raw text to a vendor, which breaks the privacy constraint.
- **GLiNER and scrubadub:** not evaluated. GLiNER is heavier and its license wasn't confirmed; scrubadub has heavy dependencies and is less tuned for names.

## Consequences

- The backend needs about 880 MB of memory for the redactor.
- About 0.1% of skill and project terms are still over-redacted, so some resume text will be slightly altered.
- **Main risk:** all scores come from fake data and rules we wrote, so 100% is a ceiling, not a real-world number. Test on real resumes when possible, and keep the redaction test suite at 100% before launch.
- Only the redactor can produce text for the LLM (see `backend/AGENTS.md`).
