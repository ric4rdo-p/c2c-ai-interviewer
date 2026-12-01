# 0003: Speech-to-text (faster-whisper tiny)

- **Status:** Accepted
- **Date recorded:** 2026-11-30

## Context

Students answer out loud, so their speech must be transcribed before the interview engine can use it. Requirements:

- Low latency, so the conversation feels natural.
- Good accuracy on technical vocabulary (e.g., "hash map," "adjacency list," "O of n").
- Free, and able to run with modest hardware.
- Student audio is sensitive. Ideally it never leaves our own backend.

## Decision

Use **faster-whisper tiny**, running locally in the backend.

Each model was tested on 12 recorded audio prompts, run on a laptop. The prompts covered:

- homophones and similar-sounding words
- technical terms
- pauses and self-corrections
- numbers
- long explanations

| Model | Average word error rate | Typical time per clip |
| --- | --- | --- |
| faster-whisper tiny | 8.1% | 0.55 s |
| Parakeet TDT 0.6B v3 | 3.2% | 1.6 s |
| faster-whisper small, Whisper base | Close to tiny | 1.2–3.8 s |
| Whisper large v3 turbo | Lowest on most tests | 13–17 s |
| Wav2Vec2 base | 8–67% | 0.3–1.6 s |

faster-whisper tiny is about 3 times faster than the next-best option. Its errors are mostly small word substitutions (e.g., "access" for "accessed") that the LLM can usually correct from context. Larger models only pulled clearly ahead on long inputs.

## Alternatives considered

- **Parakeet TDT 0.6B v3:** the most accurate practical option. It's the fallback if accuracy becomes a problem, especially if transcription is streamed so its slower speed is hidden, or if it runs on a serverless GPU in production.
- **Whisper large v3 turbo:** most accurate, but far too slow on CPU for a live conversation.
- **faster-whisper small and Whisper base:** slightly more accurate than tiny, but 2 to 6 times slower.
- **Wav2Vec2 base:** rejected. Its error rate was too high.
- **Third-party speech-to-text APIs:** not chosen. They would send raw student audio to a vendor and add cost per session.

## Consequences

- Audio is transcribed inside our backend, in memory, and never sent to a third party. This settles the open question of whether audio may leave our servers.
- The backend needs enough CPU to transcribe in real time once it's hosted.
- Accuracy should be rechecked on recordings of real students during the pilot, especially on technical terms.
