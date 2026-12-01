# 0004: Text-to-speech (Google TTS)

- **Status:** Accepted
- **Date recorded:** 2026-11-30

## Context

The interviewer speaks its questions aloud, so interviewer text must be converted to audio. The voice needs to sound natural enough for a realistic interview, cost little per session, and work in the browser.

## Decision

Use **Google Cloud Text-to-Speech**, called from the backend.

## Alternatives considered

No written comparison was recorded for this choice. Add one here if the choice is revisited (for example, browser-native speech synthesis or a self-hosted model).

## Consequences

- Only interviewer text goes to Google: questions and follow-ups. That text is generated from redacted inputs, so it contains no student PII. Student audio never goes to the text-to-speech service.
- The Google credentials stay in the backend and are never exposed to the frontend.
- Text-to-speech cost should be included in the cost-per-session logging.
- Check with C2C about which cloud services are acceptable before the tool is hosted.
