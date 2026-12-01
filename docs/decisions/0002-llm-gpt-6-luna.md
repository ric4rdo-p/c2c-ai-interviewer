# 0002: LLM (GPT-6 Luna)

- **Status:** Accepted. The per-session cost still needs C2C's budget approval.
- **Date recorded:** 2026-11-30

## Context

The interview engine needs an LLM to decide follow-ups, generate resume-based questions, and score answers against the rubric. C2C is a free nonprofit, so cost per session must be low. The model also has to:

- return reliable structured (JSON) output
- keep context across a full 15 to 30 minute interview
- handle concurrent sessions without hitting rate limits

## Decision

Use **GPT-6 Luna** ($0.10 per million input tokens, $0.50 per million output tokens).

- **Cost:** the lowest of the commercial options compared.
- **Rate limits:** at least 2 million tokens per minute, so rate limits won't be a problem.
- **Context window:** about 1 million tokens, enough to hold a whole interview.
- **Output quality:** in prompt tests, all candidate models produced similar quality and reliable JSON. Prompting and transcription quality matter more than the model choice.

### Estimated cost

Exact cost depends on the final prompts. Estimates per prompt:

| Scenario | Input tokens | Output tokens | Cost per prompt |
| --- | --- | --- | --- |
| Low | 1,300 | 500 | $0.00038 |
| Typical | 4,300 | 1,000 | $0.00093 |
| High | 10,500 | 1,500 | $0.00180 |

At about 10 prompts per interview, that's about $0.004 to $0.018 per interview, or $3.80 to $18.00 per 1,000 interviews.

## Alternatives considered

- **Anthropic models:** rejected on price. All were significantly more expensive than Luna.
- **Gemini:** rejected. Benchmarks are comparable to Luna, but prices rise to $1.50 / $7.50 per million tokens in 2027, including older models.
- **Open-weight models through inference providers (e.g., Hugging Face, Grok):** rejected.
  - Price is similar to Luna, but benchmark quality is lower.
  - Context windows are smaller (about 100,000 tokens).
  - Rate limits are tight; for example, Groq allows 8,000 tokens per minute.
  - Their main advantage, fine-tuning and customization, isn't needed for this use case.

## Consequences

- Student text goes to an external provider, so every LLM input must pass through PII redaction first (see [0005](0005-pii-redaction-presidio-spacy.md)).
- Log token counts and cost per session from the start, to check against C2C's budget.
- The LLM sits behind a provider interface, so the model can be swapped if prices or quality change.
