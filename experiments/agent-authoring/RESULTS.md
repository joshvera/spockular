# Results: can an agent write Spock as well as TLA+?

Run Dec 6 2026 to the plan in `PREREGISTRATION.md` and its Amendments 1 and 2: 12 trials
with Claude Opus 5.5 (3 per language on each of two systems), then 6 with Claude Sonnet 5.5
on Raft. Fresh context each. Reviewed adversarially (Fable, graded 3/5) before merge; this
version addresses that review's findings.

## Answer

**No difference detected, in a pilot that hit a ceiling.** This is not evidence that the
languages are equivalent for agents.

- All 18 runs reached a clean check and caught the seeded bug on their first phase-B check.
- Opus reached its first clean check in fewer checks with Spock (median 1 against 2),
  because every Opus TLA+ run's first check failed on a syntax, scope or type slip. Sonnet:
  median 2 in both languages.
- 17 of 18 final models match the reference model's distinct-state count; 16 of those also
  match its transition count and depth. The odd one of the 17 (r1) models no-op calls as
  stutter steps, which changes the transition count but not the reachable states.
- The 18th (t4, Sonnet, TLA+) is a wrong model that still checked clean and caught the
  seeded bug. That is the most useful observation here: a clean check plus a caught seeded
  bug did not show that the model matched the code.

Why the pilot can't say more: n = 3 per cell, every cell at ceiling, runs within an arm are
not independent (t3/t4/t5 share text and even the same name clash at the same line), both
systems are ~110-135 lines of Rust with bounds, environment and invariants handed over, and
phase B mirrors a one-token diff the agent is shown.

## Pre-registered decision rule

"Spock's successes at least TLA+'s, and Spock's median rounds_A at most 1.5x TLA+'s + 2."

| Cell | Successes Spock / TLA+ | Median rounds_A Spock / TLA+ | Rule |
|---|---|---|---|
| Opus, Raft | 3 / 3 | 1 / 2 | met |
| Opus, inbox | 3 / 3 | 1 / 2 | met |
| Opus, both (pooled; pooling was not pre-registered) | 6 / 6 | 1 / 2 | met |
| Sonnet, Raft | 3 / 3 | 2 / 2 | met |

Success here is as pre-registered: both phases met and the agent's report names the
failing invariant (`reports.md`). It does not require a faithful model, so t4 counts as a
success.

## Table

| | Opus Spock | Opus TLA+ | Sonnet Spock | Sonnet TLA+ |
|---|---|---|---|---|
| Runs | r1 r3 r6 s2 s3 s4 | r2 r4 r5 s1 s5 s6 | t1 t2 t6 | t3 t4 t5 |
| Phase A clean | 6/6 | 6/6 | 3/3 | 3/3 |
| Seeded bug caught on first phase-B check | 6/6 | 6/6 | 3/3 | 3/3 |
| rounds_A per run | 1,1,1,1,1,2 | 2,2,2,2,2,3 | 1,2,2 | 2,2,1 |
| Failed checks before first clean | 1 | 7 | 2 | 2 runs |
| Matches reference distinct states | 6/6 | 6/6 | 3/3 | 2/3 |
| Also matches transitions and depth | 5/6 (r1 stutters) | 6/6 | 3/3 | 2/3 |
| Tokens per run, mean (reported) | 67k | 47k | 59k | 45k |
| Tool calls per run, mean (reported) | 10.5 | 6.0 | 7.0 | 5.3 |

References: Raft 326,997 distinct states, 5,058,832 generated, depth 21; inbox 119 states,
677 generated, depth 14 (`reference/`). Run-to-arm mapping: `order*.json`. Agent wall times
are left out: on Raft they are mostly TLC's own 45-95 s check (six agents shared four cores),
so they measure the checker, not the authoring.

Phase B reruns: t3, s5 and s6 each ran a second phase-B check only to read the invariant
name their output filter had cut; rounds_B counts the first, which already reported it.

## Failed checks, by class

| Run | Class | What | Caught |
|---|---|---|---|
| r2, r5 (Opus TLA+) | H2 | `None == -1` with only `Naturals` (no unary minus) | parse |
| r4 (Opus TLA+) | H3 | `Nil == "none"` compared with integer ids | during search, state 24 |
| s1, s5, s6 (Opus TLA+) | H2 | set map whose bound names an earlier bound variable | parse |
| s5 (Opus TLA+) | H1 | `A \cup B \ C` precedence conflict (TLC gave line 50, col 36) | parse |
| s4 (Opus Spock) | H1 | set comprehension with two `for` binders | parse |
| t2 (Sonnet Spock) | H3 | `require let P = one_of(...)`; `one_of` must be bound by `let` first | compile |
| t6 (Sonnet Spock) | H3 | `any m: Msg {..}` over an infinite type; must be `any m in self.msgs` | compile |
| t3, t4 (Sonnet TLA+) | H2 | action named `Append` clashes with `Sequences!Append` | parse |
| t4 (Sonnet TLA+) | H1/H2 | `\E n` scoping across a `Next` disjunction (same run) | parse |
| t4 (Sonnet TLA+) | S, never caught | see below | audit only |

- **H4 (unassigned variable, double assignment): none in 18 runs.** The class Specular's
  CFA `vav` check targets never arose, so this pilot says nothing about whether Spock's
  struct-update form saves those rounds.
- **t4's wrong model.** Its `HandleV` ends with `UNCHANGED <<votedFor, log, msgs>>`, but the
  code's `observe_term` resets `voted_for` when a Vote carries a higher term. With that one
  update added the model has exactly the reference's 326,997 states and 5,058,832
  transitions. Effect: a node that moves to a newer term on a Vote still thinks it voted,
  so the model refuses votes the code grants. Reclassified from H4 to S: the variable is
  framed, just wrongly. Hypotheses, not tested here: CFA's `vav` would not flag it (every
  variable is assigned or UNCHANGED); a Spock author could make the same mistake by leaving
  a field out of `Self { ..self, ... }`; trace validation or tests generated from the model
  and run against the code would catch it, since the code can grant a vote the model can't.
- **Coverage audit (pre-registered metric 4, run after the review).** TLC `-coverage` on all
  nine TLA+ finals: every action and every sub-expression has a nonzero count
  (`audit/tlc-coverage-*.txt`). `spock check --cover actions` on all nine Spock finals:
  every action has a step. t4 passes this audit too, so coverage can't catch its error;
  only the state count did.
- One near miss caught by the agent itself (s4, Spock): its RingIsRecent invariant first
  called the model's own `seen`, so phase B's change to `seen` would have changed the
  invariant. Language-neutral.

## Checker time (final phase-A models, 3 runs each, 1 worker)

| Model | Spock median | TLC median |
|---|---|---|
| Opus, Raft | 2.27, 0.97, 1.25 s | 42.4, 35.4, 42.2 s |
| Sonnet, Raft | 1.70, 1.82, 2.38 s | 87.0, 45.2 (t4, wrong model), 42.2 s |
| Opus, inbox (119 states) | 0.02 s each | 0.69-0.74 s (JVM start) |

On Raft Spock is roughly 20-40x faster for the same state graph; that gap held in the
reviewer's re-runs. Within one checker, how the agent wrote the model moves the time by
about 2x (t3's TLC model vs the others), but Spock times also vary 40-50% between sessions
(the reviewer measured r3 at 1.33-1.55 s), so treat within-checker differences as noise-level.
Data: `timing.json`, `timing-sonnet.json`; script: `harness/timing.py`.

## Cost

Opus, 12 trials: 684,736 subagent tokens (Spock 401,789; TLA+ 282,947). Sonnet, 6 trials:
313,007 (Spock 176,714; TLA+ 136,293). Spock runs read SKILL.md, the RFD and examples: about
20k more tokens per run for Opus and 13.5k for Sonnet. Token and tool-call counts come from
the subagent harness and are not in the repo.

## Deviations from the plan

- **Coverage audit** was run only after the review, not before writing results. Its outcome
  is above.
- **Agent transcripts were not saved.** `reports.md` keeps the report fields the success
  criterion needs; the check logs are complete and match the experimenter's local copies
  byte for byte (the reviewer verified this).
- **Pooling** of Opus over both systems was not pre-registered; the rule holds per cell.
- **t4's error** is classified S, not H4 (H4 was defined as unassigned or doubly assigned).
- **Wrapper edit:** after the first 12 trials `check.py` gained `TLC_JAR`/`SPOCK_BIN`
  environment overrides; the defaults are the paths the trials used.
- **Prompt change:** Amendment 1 added "write nothing outside the run directory, not even
  /tmp" for system 2 and the Sonnet batch. The Opus Raft prompts lacked it
  (`harness/prompt-template-v1.txt`; every rendered prompt is in `prompts/`).

## Caveats and confounds

- **Writes outside the run directory (Opus Raft batch).** r1, r3 and r6 (Spock) all used
  `/tmp/raft_good.spock`; it ended up holding r3's model, and r6's third check ran r1's file.
  r4 (TLA+) wrote `/tmp/r4bak.tla`, and one run wrote `/tmp/lib_a.rs`. rounds_A is
  unaffected (r6's first, own check was clean) and r6's timing uses its own snapshot. Without
  transcripts nobody can show that runs didn't read each other's directories. Future batches
  should give each run its own TMPDIR or container.
- **Asymmetric reference.** Spock runs got `spock skill`, RFD0001 and 130 example specs; TLA+
  runs got nothing. The corpus was screened only for `raft|requestvote`; it still holds
  Paxos, Multi-Paxos, voting, Chang-Roberts, a replicated log and a retrying-delivery spec,
  which are close in structure to both tasks. Nothing was screened for system 2.
- **Spock's check cache** answers a repeated check instantly; TLC has none. rounds_A doesn't
  count repeats after the first clean check, so it is unaffected.
- **The seeded change was readable early:** `.tools/lib_b.rs` and `phase_b.md` sat inside each
  run directory during phase A. No log shows an agent using them, but without transcripts
  that can't be ruled out.
- **The 20-check cap** was only in the prompt; no run came near it.
- **Fidelity check = state count.** It catches a wrong model only when the error changes the
  reachable states (or, with the transition count, the edges). The reference models are the
  experimenter's own; the reviewer read both against the Rust and found no discrepancy, but
  neither was validated against the code mechanically.
- **Versions.** TLC: the jar fetched from the tlaplus v1.8.0 release URL reports `TLC2 Version
  2026.12.06.053005 (rev: ee917f6)`, sha256
  `28db9aefb82351b746c3d87cfab58a9c82ae704ebcc9ee7544b79e68462d6f1b`. Spock: built from
  joshvera/spock `ce67439e9a3a81f7e4326c0ec773253829f7780a` (`spock 0.13.0`), binary sha256
  `3bafdf4a89a2d245549418a58a3169888bd42c3c682270c75d6d8a577c9dd141`.

## What this means for Spockular (provisional)

- **On small, fully specified systems, writing Spock was not the bottleneck** for Opus or
  Sonnet given Spock's docs. Whether that holds for larger systems, or when the agent has to
  choose bounds, environment and invariants itself, is untested.
- **The risk this pilot did surface is fidelity.** A clean check and a caught seeded bug
  did not show that t4's model matched the code. Spockular should keep a model-vs-code step
  (trace validation, or tests generated from the model and run against the code) rather than
  accept a model on those two signals alone. That this step would have caught t4 is a
  hypothesis worth one cheap test: run Spock trace validation (or the generated tests) on a
  Spock port of t4's mistake.
- **Docs-only controls may hit this ceiling.** An ablation whose control is "agent with Spock
  docs and no skill" should expect good models on small systems.
- **Cheap Spock doc fixes** (agents guessed or tripped on these): match syntax for variants
  with named fields; which methods `Seq` has; comprehensions take one binder; ranges may have
  non-constant bounds; `one_of` must be bound with `let` before matching; quantify over a set,
  not an infinite type; a re-check of an unchanged spec is answered from the cache.

## Next, if wanted

1. Done: `t4-check/README.md`. Trace validation of random code runs catches t4's mistake in
   about 1 run in 7 (voted_for logged), and tests generated with `--cover writes` catch it
   (5 of 79 write cases); actions and guards cases alone don't.
2. A larger system where the agent picks bounds, environment and invariants, scored on
   fidelity directly (model traces replayed against the code), with runs isolated.

## Files

- `PREREGISTRATION.md`; `reports.md` (agents' reported results).
- `harness/`, `harness2/`: what each agent saw for system 1 and 2; `harness/setup_runs.py`
  recreates a batch (run folders and prompts) given a reference directory from
  `harness/build_spock_ref.sh`; `harness/timing.py` re-times final models.
- `prompts/`: all 18 prompts as sent. System 2's were regenerated with `setup_runs.py`
  (not kept at the time); system 1's and the Sonnet batch's regenerate byte for byte.
- `reference/`: the experimenter's TLA+ reference models.
- `audit/`: TLC coverage output for the TLA+ finals.
- `runs/<id>/`: language, every check with output and spec snapshot (`runs.jsonl`), final
  phase-A and phase-B specs.
