---
name: spock-trace
description: Stage 4 of the Spock loop - validate a replay or log with spock trace, strictly, and read its verdict. Use when judging what an implementation did against a Spock model.
---

# trace: let Spock judge

1. Run `spock trace spec.spock run.jsonl --model M --strict --json` on every
   replay. Exit codes: 0 matches; 12/13 matches but an invariant or step
   property fails; 14 no behavior matches (or a refused input the model
   enables in every state the run could be in); 16 a coverage gate missed; 18
   too many inconclusive refusals; 150 an error in the spec or trace.
2. **Strict mode** judges refusals: a refusal fails if the model enables that
   input in every state the run could be in. Without it, a system that refuses
   everything passes.
3. **Read the failure from the first line that doesn't match**: the report
   names the line, the actions the spec would take there, and a matching
   prefix. That line, not the last one, is where to start reflect.
4. **Coverage gates** catch a suite that never exercises something:
   `--require-all-fields` (every field observed at least once) on at least one
   run per suite. Treat a gate failure as a missing case or a driver that
   doesn't observe, not as noise.
5. **Keep it exact.** Fully observed lines give one candidate state; if the
   report says the run could be in many states, log the missing parameter or
   choice (playbooks/logging.md) rather than raising `--max-states`.
6. A matching trace is only evidence if a broken system would not match.
   That is reflect's job.
