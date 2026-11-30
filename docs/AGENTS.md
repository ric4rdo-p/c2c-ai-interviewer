# Docs: agent rules

Read the root `AGENTS.md` first. This file adds rules specific to the docs.

## Structure

This is the recommended layout and may change as the code grows. If the code and this tree disagree, follow the code and update the tree.

```
docs/
  architecture.md     System overview and data flow
  data-contract.md    Export API schema agreed with C2C for HireWheel
  decisions/          Decision records, named NNNN-short-title.md
  runbook.md          How to run, configure, and maintain the tool (added before handoff)
```

## Rules

- If a change alters behavior, setup, config, or the API, update the matching doc in the same PR.
- Record tool and architecture choices in `decisions/` (for example, picking the LLM or the speech-to-text engine, or changing how data flows). Routine library additions don't need a record. Use four sections: Context, Decision, Alternatives considered, Consequences. Don't edit an accepted decision. Write a new one that replaces it.
- Write for C2C maintainers who weren't on the team: plain language, short sections, exact commands.
- Don't copy code into docs; link to the file instead. Don't repeat what another doc already says; link to it.
- Never put secrets, real student data, or PII in examples. Use obviously fake data.
- Changes to `data-contract.md` need approval.
