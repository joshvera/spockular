# Results: can an agent write Spock as well as TLA+?

Run Dec 6 2026 to the plan in `PREREGISTRATION.md` (and its Amendment 1). 12 trials, Claude
Opus 5.5, fresh context each, 3 per language per system.

## Answer

On these two systems, yes. Every Spock run and every TLA+ run wrote a faithful model, got
it clean, and caught the seeded bug in its first phase-B check. Spock runs got to a clean
check in fewer rounds (median 1 against 2), mostly because every TLA+ run's first check
failed on a syntax or scope error. The pre-registered rule ("Spock's successes at least
TLA+'s, median rounds at most 1.5x TLA+'s + 2") is met.

That is a weak result. Both systems hit a ceiling: no run in either language made a
modelling mistake, so the experiment shows that Opus reads and writes Spock without
trouble given `spock skill`, RFD0001 and the corpus. It does not show where the two
languages part ways on harder systems or with a weaker model.

## Table

| | Spock (n=6) | TLA+ (n=6) |
|---|---|---|
| Phase A clean | 6/6 | 6/6 |
| Seeded bug caught | 6/6 (1 check each) | 6/6 (1 check each) |
| rounds_A, checks to first clean, per run | 1, 1, 1, 1, 1, 2 | 2, 2, 2, 2, 2, 3 |
| rounds_A median | 1 | 2 |
| Failed checks before clean (H1-H4) | 1 | 7 |
| Modelling errors (S: a wrong model the checker caught) | 0 | 0 |
| Final model = reference state count | 6/6 | 6/6 |
| Tokens per run, mean (range) | 67k (61-73k) | 47k (45-50k) |
| Tool calls per run, mean | 10.5 | 6.0 |
| Agent wall time per run, median | 51 s | 64 s |

Systems: r1-r6 = Raft leader election (reference: 326,997 distinct states); s1-s6 = inbox
with a 3-slot dedup ring (119 states). Run-to-language mapping: `order.json`,
`order2.json`.

Every final phase-A model, in both languages, has exactly the reference model's distinct
state count, so all twelve describe the same state graph. Every phase-B check reported the
pre-registered invariant: VotesBacked (Raft, 5 states) or NoDuplicateEffects (inbox, 8
states), the same depths as the reference.

## Hygiene errors

Every failed check, classified as pre-registered:

| Run | Class | What | Caught |
|---|---|---|---|
| r2, r5 (TLA+) | H2 name | `None == -1` with only `Naturals`, which has no unary minus | parse, <1 s |
| r4 (TLA+) | H3 type | `Nil == "none"` compared with integer node ids | during search, at state 24 |
| s1, s5, s6 (TLA+) | H2 scope | `{<<a,b>> : a \in S, b \in S \ {a}}`, a set-map bound naming an earlier bound variable | parse, <1 s |
| s5 (TLA+) | H1 syntax | `A \cup B \ C` without parentheses (TLC's error had no line number) | parse |
| s4 (Spock) | H1 syntax | a set comprehension with two `for` binders | parse |

- **H4 frame errors (missing UNCHANGED, double assignment): zero in all twelve runs.** The
  class Specular's CFA `vav` check targets never arose, so this experiment can't say whether
  Spock's struct-update form saves those rounds. The final-state counts matching the
  reference also rule out a silent one (a double assignment would disable a branch and
  shrink the graph).
- TLA+'s untyped sentinel is the one place a type system would have helped: r4's
  string-vs-int mix only surfaced during search, and r2/r5's `-1` sentinel needed `Integers`.
  Spock runs wrote `Option<Node>` and never met the issue.
- Every other TLA+ error was cheap: SANY reports it in under a second. Each costs one round.
- One near-miss neither checker would catch (s4, Spock): its RingIsRecent invariant first
  called the model's own `seen`, so phase B's change to `seen` would have changed the
  invariant too. The agent noticed and fixed it before running. Language-neutral.

## Checker time (final phase-A models, 3 runs each, 1 worker)

| System | Spock median | TLC median |
|---|---|---|
| Raft (327k states) | 2.27 s, 0.97 s, 1.25 s | 42.4 s, 35.4 s, 42.2 s |
| Inbox (119 states) | 0.02 s each | 0.69-0.74 s (JVM start) |

On Raft Spock is 16-44x faster per run (median ~34x). The spread inside Spock (0.97 to
2.27 s) comes from how each agent wrote the model, so writing style matters about 2x.
Times: `timing.json`; script: `harness/timing.py`.

## Cost

All 12 trials: 684,736 subagent tokens (Spock 401,789; TLA+ 282,947), about 13 minutes of
agent time in total. Spock runs read more (SKILL.md, the RFD, example specs), which is the
~20k-token premium per run. Building the harness, reference models and write-up were extra,
in the coordinating session.

## Deviations and caveats

- **n = 3 per arm per system, and a ceiling.** The table can't show a small gap, and with
  zero modelling errors anywhere it can't show a large one either.
- **One model, Opus.** Specular reported Sonnet doing far worse on TLA+; nothing here
  speaks to Sonnet or Haiku on either language.
- **Asymmetric reference.** Spock runs got `spock skill`, RFD0001 and 130 example specs;
  TLA+ runs got nothing. That is how each would be used, but it means "as writable as TLA+"
  is "as writable as TLA+ given its docs".
- **Specified environment.** SYSTEM.md fixed the bounds, network semantics and invariants.
  Choosing those is a large part of real modelling and was not tested.
- **Cross-run leak (system 1).** r1 and r6 (both Spock) each backed up their spec to
  `/tmp/raft_good.spock`; r6's third check ran r1's file. r6's rounds_A is unaffected (its
  own first check was clean) and its timing uses its own run-1 snapshot. System 2's prompt
  forbade writing outside the run directory.
- **Extra checks.** Several runs spent a check on a self-chosen sanity mutation, and Spock
  re-checks of an unchanged file were answered from the cache. rounds_A counts only up to
  the first clean check, so neither affects it; both appear in `runs/*/runs.jsonl`.
- **TLC version.** tla2tools v1.8.0 release jar, not a nightly.

## Next experiment, if wanted

The cheap way past the ceiling is to run the same harness with Sonnet (and Haiku), still
3 per arm, about 0.6M tokens per batch. After that, a larger system with an unspecified
environment (agent picks bounds and network) would test modelling judgement rather than
syntax.

## Files

- `harness/`, `harness2/`: what each agent saw (system 1 and 2), the check wrapper, the
  phase-B diff, the prompt template.
- `reference/`: the author's hidden TLA+ reference models.
- `runs/<id>/`: language, every check with its output and a snapshot of the spec
  (`runs.jsonl`), and the final phase-A and phase-B specs.
