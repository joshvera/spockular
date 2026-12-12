# Base-rate batch: control arms only (2026-12-09/10, Mac)

Pre-registered in docs/ablation.md ("Base-rate batch"): no skill arm is bought for a task
unless its control fails at least 25% of that task's units. Result: **no task reaches
25%; every skill stays dropped.** Agent cost ~$30 (batch + reruns).

| Task | Control result | Fails | Verdict |
|---|---|---|---|
| Spock loop, Sonnet 5.5 (KV s0, s1, Paxos s0) | kills 28/28, 28/28, 29/32 (Paxos: 30 viable, Opus stage-1 control got 30/32); no false alarms; ~$0.6 a run | 0 of 3 false alarms; Paxos under the 95% bar, as was Opus | closed: docs suffice even for a cheaper model |
| Harder triage on raft-rs (`triage2`: no "exactly one defect", 3 two-defect, 3 single, 2 clean units), Opus and Sonnet | after the 90-min reruns (`../base-rerun/`): Opus 8/8 found, Sonnet 8/8 found, 0 wrong fixes, no test edits | 0 of 16 | drop the triage skill for good |
| Driver audit base rate (`driver_bare`, raft-rs, no contract in the prompt), 6 Opus runs | 4 drivers pass clean and kill 6 of the 30-mutant sample, exactly the reference driver's 6; s0 compiles and is rescored below; s2 stopped mid-build under heavy machine load and does not compile | 1 of 6 (s2) | drop the audit skill (rule: fewer than 2 bad of 6) |

Notes:
- In this batch, 17 of 22 triage2 and driver_bare runs hit their wall cap (15 of 16 triage2). The main cause was a harness
  bug: the agent's environment lacked the target's `SPOCK_VM=1`, so the agents' own
  raft-rs suite runs took 115-1,844 s (over 15 min without it in a clean check) against
  ~75 s for the judge. Fixed in 02e51c3; the reruns also prebuild the suite before the
  clock (`--prewarm`). Under the fixed conditions every rerun finished well inside 90 min
  (89-3,590 s).
- Heavy load from other threads' jobs (FuzzTLA, a redb grow run; load 30-235) stretched
  driver_bare s0 to 6.4 h and s2 to 2.3 h. Both agents ended while waiting on a build.
- driver_bare s0: the Mac's judge reported `compile_error`, but the same driver source
  compiles on a clean build. Rescored in the cloud (2026-12-12, same harness and sample): clean suite passes and it kills the same 6 mutants as the reference (098, 113, 272, 283, 391, 400), no internals writes. It counts as good; the Mac row is left as recorded.
- Opus triage2 t2-driver was voided by the old `.scratch` audit rule; the match was the
  agent's own `ws/.scratch_tn.py`, so it counts (rule narrowed in 02e51c3).
- Logging field-deletion units were not run: no testbed target emits real logs yet.
