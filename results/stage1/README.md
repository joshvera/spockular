# Stage-1 screen results (2026-12-07/08, Opus 5.5 via claude -p on Josh's Mac)

28 scored runs, ~$50 agent cost. Both skills fail their pre-registered rules
(docs/ablation.md).

| Screen | Result | Verdict |
|---|---|---|
| Triage redraw, raft-rs (6 units x 2 arms) | Both arms found 6/6, 0 wrong fixes; $3.29 control (5 of 6 costs recorded), $3.46 skill | **stop**: second ceiling (Paxos in stage 0, raft-rs here), so this testbed can't measure the triage skill |
| Spock loop, 3 systems x 3 seeds (Paxos seed 0 from stage 0) | Kills (per seed) Paxos control 30/30/30, skill 30/29/29; KV store 28 every run; inbox control 35/35/33, skill 35/35/35. No false alarms | **drop**: fails "2 of 3 systems" (Paxos: one fewer kill by majority; KV store: equal kills at 1.18x cost; inbox: equal kills at 0.76x cost, above the 0.67 bar) |

Loop cost per system over 3 seeds (stage-1 seeds only for Paxos, 2 runs): Paxos
$10.50 control / $6.33 skill, KV store $5.19 / $6.11, inbox $7.80 / $5.93.
Per the ablation, a loss means Spock's docs already teach the loop: put the
effort into the docs.

Caveats:
- Wall times are not comparable: FuzzTLA and eval measures shared the Mac (load
  5-130, logged per run in stage1.log), and orphaned kill-table test binaries
  inflated loop runs 24-26 until 2ae659e killed whole process groups.
- Convergence time (first passing suite) was not extracted; the cost rule is
  read from total run cost, a proxy for tokens.
- Most raft-rs triage runs ran to the 45 min wall cap after fixing the bug
  (agents kept re-running the slow release suite); found is scored on the
  workspace at the cap. Two capped runs have no recorded cost.
- raftrs-driver-017 and raftrs-model-008 were not real units (stale shared
  build during drawing; they pass the suite on a clean build). Replaced by
  driver-004 and model-002 at 75591e8; their usage-limit-voided runs are removed.
- The first raftrs-400 control run (broken Homebrew protoc, heavy load) is in
  `excluded/` and not scored.
- 8 runs were voided by the subscription's weekly limit and rerun; voids are in
  stage1.log.
- `screen.json` is `python3 -m harness screen`, which applies the stage-0 rules
  and reads only one loop run per arm; its "redraw"/"advance" labels are not
  the stage-1 verdict. The table above applies the stage-1 rules by hand. Total
  scored cost from it: $49.28.
