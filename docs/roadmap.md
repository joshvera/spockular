# Spockular roadmap

Spockular holds the agent-layer skills that sit on top of Spock. A skill lives
here when it needs an LLM, judgment about a specific system, or anything else
that cannot give the same answer twice. Anything exact and scalable belongs in
Spock instead.

Every skill here is an experiment. It ships as "evidenced" only after it passes
the ablation in [ablation.md](ablation.md). A skill that has not run that test
says so in its header.

## Where the Specular ideas went

Each idea from Specular was scored on 2026-12-06 against a rubric fixed before
any scoring (the full table and reasons are in the project report
"Specular ideas for Spock and Spockular"). The short version:

| Idea | Placement | Why |
|---|---|---|
| Count trace coverage only from logged steps | Spock fix (cut or repair `--require-all-actions`) | Spock counts hidden steps as covered today |
| Classify why a replay diverged: direction and location | Spock fix (compute over every possible state, not a sample of 3) | Decidable from the checker's data |
| Classify who is at fault: model, system, harness or log | Spockular: **triage** | Needs intent, so needs judgment |
| Public-API-only drivers | Spock fix (strict case files) + Spockular: **driver audit** | Case files are checkable; "what counts as the real API" is per system |
| Name the `require` that disabled an action | Spock, if W2's experiment shows it separates bugs | Exact, but value unproven |
| `[start, end]` interval traces | Reject | Spock's Slice 3 and RFD0019 already cover ordering, without clocks |
| Per-pin access level field | Reject | Belongs to driver methods, not pins |
| Map a code diff to spec actions | Reject as selection. Hint: score offline against eval 3a kill data and a name-match baseline | If the baseline ties, it is a Spock ordering; build the hint only for a slow target |
| Bug-reproduction ladder with sleeps | Reject; keep one rule: no sleeps, no source edits | Sleeps make flaky tests; inputs-only cases replay the path |
| Invariant mining with cited evidence | Spockular: **ablation 4** (loose-model recovery), if the feasibility count finds >= 16 units | Scored on models with one guard deleted; citations checked against mutants at the cited lines |
| Per-scenario model splitting | Reject (picking) until >= 12 mutants are missed with goals `BudgetExhausted`; defer `cases check --model REF` in Spock | No budget-limited unit exists today |
| Trace validation against invariants | Already in Spock (trace exits 12/13) | |
| 90% coverage target | Reject | A number agents will game |
| Logging rules for agents writing mappers and instrumentation (from "What trace logs should record") | Spock: log-line reference doc, per-line ambiguity report, trace lints. Spockular: the full 12-rule playbook and the agent loop that adds missing log fields | The rules Spock can check stay in Spock; the playbook ships labelled unevidenced until the agent loop passes ablation.md |

## Skills to build

1. **Triage.** Input: Spock's typed divergence facts (direction, step, state
   set, failing `require` if available) plus source. Output: one of model too
   strict, model too loose, system bug, harness or log wrong, abstraction gap,
   with cited evidence. Hard rule: never loosen a model or comparison just to
   make a run pass. Endpoint: wrong-fix rate.
2. **Driver audit**, gated on a base-rate check first. Have agents write at
   least 12 drivers for testbed systems with no skill. Count drivers that kill
   fewer machine mutants than the reference driver or that write target
   internals. If fewer than 2 of 12 are bad, stop: there is nothing to audit.
   Otherwise the skill lists, per driver method, the target items it touches,
   flags internals and test-only items, and records the access class.

3. **Spock loop.** It teaches an agent to compose Spock's own features: spec,
   check, guard-goal cases, typed driver, `trace --strict`, then reflect. It
   bundles the ideas rejected as "Spock already does this" into the workflow
   an agent actually needs. It is scored as a whole build against the frozen
   mutant sets, with only Spock's docs as the control (ablation.md, Ablation 3).
   It is written as five chained skills (spec, cases, drive, trace, reflect)
   but tested as one bundle; leave-one-out on the stages runs only if the
   bundle wins.

4. **Invariant mining with cited evidence**, gated on a feasibility count.
   Build loose-model units (one `require` deleted, gold invariant held out) and
   run Ablation 4 in [ablation.md](ablation.md) only if at least 16 exist.

5. **History requirements: ghost fields or past operators**, gated, not
   scheduled. Spock's F0009 keeps `spock trace` without a past monitor and
   documents ghost-field idioms instead; its third condition for reopening is
   this study. At least 10 authors per arm write the same history requirements
   as past properties and as ghost fields, graded by verdict equivalence
   against a verified reference on a model with merged paths. Run it only once
   F0009's first two conditions hold (binders and constraints admitted in
   history predicates, and past properties used in two non-example specs). If
   ghosts are wrong materially more often, that reopens the monitor in Spock;
   if not, a "write history requirements" section in the `spock-spec` skill is
   the candidate, and it gets an ablation like any other skill.

## Guidance (unevidenced)

- [`playbooks/logging.md`](../playbooks/logging.md): the 12 logging rules,
  the trace-and-fix loop for logging, and the judgment calls the agent owns
  (check-only fields, logging a choice or lifting it into the spec, benign
  ambiguity). It is part of the Spock loop skill's drive and trace stages, and
  Ablation 3 tests it as part of that bundle. It gets no ablation of its own,
  because the bundle's mutant kills already measure whether the logging
  detects anything.
- [`playbooks/model-widening.md`](../playbooks/model-widening.md): choosing
  what to add to a model next from implementation coverage. The exact part is
  conformance-testbed's `eval/gapmap` (frontiers, stake, features grouped by
  reference tests). The agent names features, prices them and chooses. Scoring
  would use knock-out units (a branch or config removed from spec and driver),
  which do not exist yet.

## Not building

Scenario picking (until its trigger fires), a standalone sleep-free ladder,
and plumbing such as dispositions or bring-your-own-model.
None of them has an ablation that could fail at a size we can afford. Plumbing
can be adopted for taste later, labelled unevidenced.

## Milestones

| # | Milestone | Exit test |
|---|---|---|
| 0 | Repo, license, roadmap, ablation design | This document merged |
| 1 | Harness: run an agent arm on one mutant unit, judge "found" by Spock replay | One unit runs end to end in both arms; verdict comes from Spock, not the agent |
| 2 | Unit sampler over the frozen testbed mutant sets, with recorded seed | Same seed gives the same units |
| 2b | Stage 0 screens for all three ablations (20 runs, about $100-$600); doubles as the costing run | Each skill is dropped or advanced under the pre-registered screen rule; stage 1 cost re-estimated from measured tokens |
| 3 | Triage skill + its ablation run | Passes or is killed under ablation.md; result checked in |
| 4 | Driver-audit base rate | 12 unskilled drivers scored; go or stop recorded |
| 5 | Driver audit ablation, only if milestone 4 says go | Passes or is killed; result checked in |
| 5b | Spock loop skill + Ablation 3 (18 build runs) | Passes or is killed; if killed, improve the Spock docs instead |
| 5c | Diff-hint offline scoring over eval 3a data | Agent ranking vs name-match baseline recorded |
| 5d | Invariant-mining feasibility count | Number of loose-model units recorded; go if >= 16 |
| 5e | Ablation 4, only if 5d says go | Passes or is killed; result checked in |
| 6 | Blind pilot (eliben/raft two leaders, raft-rs, rabbitmq/ra pre-vote) | Reported only, never counted; checks external validity |

## Dependencies on Spock

Triage is only as good as Spock's divergence facts. It depends on the Spock
fixes proposed to the trunk plan: divergence kind computed over every possible
state, typed trace errors with a `cause`, and strict case files. Spockular will
not work around those gaps in prompt text.
