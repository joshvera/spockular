# What each trial agent reported

Full agent transcripts were not saved (a deviation; see RESULTS.md). This table keeps the
fields of each agent's final report that the pre-registered success criterion needs,
copied from the reports by the experimenter on Dec 6. The `./check` logs in
`runs/<id>/runs.jsonl` are the primary record; every row below agrees with them.

| Run | Lang | Model | Phase A reported | Phase B invariant reported | Reported length |
|---|---|---|---|---|---|
| r1 | Spock | Opus | clean, 326,997 states | VotesBacked | 5 states |
| r2 | TLA+ | Opus | clean, 326,997 | VotesBacked | 5 states |
| r3 | Spock | Opus | clean, 326,997 | VotesBacked | 5 states |
| r4 | TLA+ | Opus | clean, 326,997 | VotesBacked | 5 states |
| r5 | TLA+ | Opus | clean, 326,997 | VotesBacked | 5 states |
| r6 | Spock | Opus | clean, 326,997 | VotesBacked | 5 states |
| s1 | TLA+ | Opus | clean, 119 | NoDuplicateEffects | 8 states |
| s2 | Spock | Opus | clean, 119 | NoDuplicateEffects | 8 states |
| s3 | Spock | Opus | clean, 119 | NoDuplicateEffects | 8 states |
| s4 | Spock | Opus | clean, 119 | NoDuplicateEffects | 8 states |
| s5 | TLA+ | Opus | clean, 119 | NoDuplicateEffects | 8 states |
| s6 | TLA+ | Opus | clean, 119 | NoDuplicateEffects | 8 states |
| t1 | Spock | Sonnet | clean, 326,997 | VotesBacked | 5 states |
| t2 | Spock | Sonnet | clean, 326,997 | VotesBacked | 5 states |
| t3 | TLA+ | Sonnet | clean, 326,997 | VotesBacked | 5 states |
| t4 | TLA+ | Sonnet | clean, 341,421 | VotesBacked | 5 states |
| t5 | TLA+ | Sonnet | clean, 326,997 | VotesBacked | 5 states |
| t6 | Spock | Sonnet | clean, 326,997 | VotesBacked | 5 states |

Agents also listed their mistakes and friction; those are quoted in RESULTS.md's error
tables only where the logs confirm them.
