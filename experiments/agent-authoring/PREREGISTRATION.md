# Pre-registration: can an agent write Spock as well as TLA+?

Committed before any trial ran (Dec 6 2026). Results go in `RESULTS.md` next to this file;
anything that departs from this plan is listed there as a deviation.

## Question

Agents have seen far more TLA+ than Spock. Is that the blocker it looks like for using
Spock as Spockular's backend? Measured on one small system, with an agent that has never
seen a spec of it in either language.

## System and task

- `harness/impl/src/lib.rs`: Raft leader election in sans-IO Rust (no replication; leaders
  append to their own log so the up-to-date check matters). `harness/SYSTEM.md` gives the
  environment (lossy, reordering, duplicating network), fixed bounds (3 nodes, terms 0..=2,
  logs of at most 1 entry) and four invariants: ElectionSafety, OneVotePerTerm,
  VotesBacked, LeaderMajority.
- Phase A: write a model of the code with the four invariants; check until clean.
- Phase B: `./begin-phase-b` swaps in the seeded bug (Vote counting drops the
  `term == self.term` check, so a candidate counts stale grants) and shows the diff as "a
  colleague's change", without calling it a bug. The agent updates the model and checks.
- Reference model (author's TLA+, not shown to agents): correct version 326,997 distinct
  states, 47 s on TLC 1 worker; seeded bug violates VotesBacked in 5 states (ElectionSafety
  also reachable).

## Arms

- **TLA+**: TLC from tla2tools.jar v1.8.0, `-workers 1`. No reference material beyond the
  agent's own knowledge and `java -cp tla2tools.jar tlc2.TLC -help`.
- **Spock**: joshvera/spock `test-generation` at ce67439, `spock check --workers 1`.
  Reference: `spock skill` output, RFD0001 (the language), and 130 specs from `specs/`
  with none mentioning Raft or RequestVote.
- Same prompt otherwise. Agent: Claude Opus 5.5 as a Claude Code subagent, fresh context per
  run, no web access asked for or allowed by the prompt. Each run works in its own directory
  and may only use `./check` (which logs every invocation with a snapshot of the spec files).
- 3 runs per arm, 6 total. Arm order shuffled with `random.seed(20261206)` (`order.json`);
  all six launched together, so order cannot teach anything across runs.
- Cap: 20 `./check` calls per phase. A run past the cap is censored at that phase.

## Metrics

1. **rounds_A**: `./check` calls in phase A up to and including the first exhaustive run with
   all four invariants and no error.
2. **rounds_B**: `./check` calls in phase B up to the first run reporting a violation of
   ElectionSafety or VotesBacked (either is the seeded bug). OneVotePerTerm or
   LeaderMajority failing instead counts as a wrong model.
3. **success**: both phases met, with the agent's report naming the failing invariant.
4. **Hygiene errors**: every failed `./check` is put in one class, from the logged output:
   - H1 syntax / parse
   - H2 unknown name, scope, arity
   - H3 type error (Spock compile error; TLC runtime "attempted to compare/apply" errors)
   - H4 frame: a variable left unassigned (missing UNCHANGED) or assigned twice / in
     conflict, the class Specular's CFA `vav` check exists for
   - S semantic: invariant violation or deadlock in phase A that the agent then fixed in the
     model (not a real bug: the correct code satisfies all four)
   - C config / CLI usage; P too slow or out of budget
   Also a post-hoc audit of each final phase-A model: TLC `-coverage` / `spock check
   --cover actions` to find actions or branches never enabled, then reading each for a
   silent frame error (double assignment makes a TLA+ branch FALSE without any error).
   Reported as: H1-H4 per arm; how many were caught before search (parse/type) vs during
   search vs never (found only in the audit).
5. **Checker time**: each final phase-A model run 3 times by the author, TLC `-workers 1`
   and `spock check --workers 1 --no-cache`; median wall time and distinct states.
6. **Cost**: total tokens and tool calls per run as the harness reports them; wall time.

## Decision rule (directional, n = 3)

Spock is "as writable as TLA+" on this system if Spock's successes are at least TLA+'s and
Spock's median rounds_A is at most 1.5x TLA+'s plus 2. With 3 runs per arm the table can
show a gap only if it is large; it cannot show equality. Any result is a pilot.

## Amendment 1: a second, harder system (before any system-2 trial ran)

System 1 hit a ceiling: all six runs were clean within 2 checks and found the bug in 1, so
it cannot separate the languages. Added before running anything on it:

- `harness2/impl/src/lib.rs`: an at-least-once broker plus a consumer with a 3-slot dedup
  ring, a batch handler that loops and mutates state within one atomic step (the second id
  must see the ring the first one updated), modular slot arithmetic, and an `AHEAD = 2`
  publish window. Bound: ids 0..=4. Four invariants: NoDuplicateEffects, AckedWereApplied,
  RingIsRecent, PublishWindow (`harness2/SYSTEM.md`).
- Seeded bug for phase B: `seen` scans `0..RING - 1`, skipping the ring's last slot.
  Success = NoDuplicateEffects violated (the others may fail too; any of the four counts if
  its counterexample shows a duplicate effect or a missed dedup).
- Reference (author's TLA+, hidden): 119 distinct states; the bug gives NoDuplicateEffects
  in 8 states.
- Same arms, prompt, cap and metrics. Shuffle seed 20261207 (`order2.json`). One prompt
  change for both arms: write nothing outside the run directory (in system 1, two Spock runs
  shared a `/tmp` backup file; see RESULTS.md).

## Amendment 2: a Sonnet batch (before any Sonnet trial ran)

Opus hit a ceiling on both systems. Josh chose (Dec 6) to add one batch with a weaker model:

- Model: Claude Sonnet 5.5 as a Claude Code subagent (`model: sonnet`), otherwise identical:
  same prompt template (`harness/prompt-template.txt`, with system 2's "no writing outside
  the run directory" rule), same tools, cap, metrics and decision rule.
- System 1 (Raft election): its larger state space and protocol logic are where a weaker
  model is likeliest to slip, and it is where checker speed differs.
- 3 runs per arm, run ids `t1`-`t6`, created by `harness/setup_runs.py 1 20261208 <dir>`
  (`order3.json`).
