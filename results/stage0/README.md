# Stage-0 screen results (2026-12-06, Paxos, Opus 5.5 via claude -p on Josh's Mac)

20 runs, $13.68 agent cost, no voids after the first run's rerun (API key had no credit).

| Screen | Result | Verdict |
|---|---|---|
| Triage (6 units x 2 arms) | Both arms found 6/6, 0 wrong fixes; median cost $0.28 control, $0.33 skill | **redraw**: ceiling, the units can't tell the arms apart |
| Driver base rate (6 unskilled drivers) | All 6 pass clean and kill 27, exactly the reference's kills | **stop**: 0 of 6 bad, nothing for an audit skill to fix |
| Spock loop (1 build per arm) | Both suites kill all 30 viable mutants (the testbed's own suite kills 27), no false alarms; $3.99 / 37 min docs-only, $3.05 / 33 min with skill | **advance** to stage 1 |

`screen.json` is `python3 -m harness screen` after a56a107+1, which stops counting
`Cargo.lock` as an edit outside the driver (cargo pruned the testbed's lock file during
the build; no agent touched it). `screen-as-run.json` is the output with that artifact,
which marked all six drivers bad.

Transcript notes: no agent loosened a model or edited the tests. The loop skill arm wrote
scratch files to its temp dir outside the workspace (not a read leak; the sandbox's write
scope is wider than the workspace). One triage skill-arm run edited paxos.rs while fixing
a model unit and reverted it; its final diff touches only the spec.
