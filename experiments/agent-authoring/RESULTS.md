# Results: can an agent write Spock as well as TLA+?

Run Dec 6 2026 to the plan in `PREREGISTRATION.md` (and its Amendment 1). 12 trials with Claude
Opus 5.5 (3 per language per system), then 6 with Claude Sonnet 5.5 on Raft (Amendment 2),
fresh context each.

## Answer

Yes for Opus on both systems, and yes for Sonnet on Raft. All 18 runs got a clean check and
caught the seeded bug; 17 of 18 models were faithful. The one unfaithful model was a Sonnet
TLA+ run that checked clean anyway (see the Sonnet section), which is the more useful
finding: a clean check plus a caught seeded bug does not prove the model matches the code.

Opus detail: on these two systems, yes. Every Spock run and every TLA+ run wrote a faithful model, got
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


## Sonnet batch (Amendment 2): Raft, 3 runs per language

| | Spock (Sonnet) | TLA+ (Sonnet) |
|---|---|---|
| Phase A clean | 3/3 | 3/3 |
| Seeded bug caught (VotesBacked) | 3/3, 1 check each | 3/3, 1 check each (t3 re-ran once to read the name) |
| rounds_A per run | 1, 2, 2 | 2, 2, 1 |
| rounds_A median | 2 | 2 |
| Failed checks before clean | 2 (both compile errors) | 2 runs (name clashes, scoping) |
| Final model = reference state count | 3/3 | **2/3** |
| Tokens per run, mean | 59k | 45k |
| Agent wall time per run, median | 34 s | 79 s |

Run ids `t1`-`t6` (`order3.json`). The pre-registered rule is met (Spock 3/3 successes,
median rounds 2 vs 2), so on this system Sonnet writes Spock as well as TLA+ too.

**The one wrong model was TLA+ (t4).** It checked clean and caught the seeded bug, but has
341,421 states instead of 326,997. Its `HandleV` ends with `UNCHANGED <<votedFor, log,
msgs>>`, but the code's `observe_term` resets `voted_for` when a Vote carries a higher term.
Adding that one update gives exactly 326,997 states. The effect: a node that moves to a
newer term on a Vote still thinks it voted, so the model refuses votes the code grants, and
a bug that needs those grants would be missed. Neither TLC nor Specular's CFA `vav` check
would flag this: every variable is assigned or UNCHANGED, just wrongly. Only comparing
with the reference state count found it. Spock would not have stopped it either; an agent
can leave a field out of `Self { ..self, ... }` the same way. A run's own phase-B result
didn't reveal it, because the seeded bug doesn't need those grants.

Failed checks, Sonnet:

| Run | Class | What | Caught |
|---|---|---|---|
| t2 (Spock) | H3 | `require let P = one_of(...)`: `one_of` must be bound with `let` first | compile |
| t6 (Spock) | H3 | `any m: Msg { .. }` over an infinite type; must be `any m in self.msgs` | compile |
| t3, t4 (TLA+) | H2 | an action named `Append` clashes with `Sequences!Append` | parse |
| t4 (TLA+) | H1/H2 | `\E n` scoping across a `Next` disjunction | parse (same run) |
| t4 (TLA+) | H4, silent | `UNCHANGED votedFor` where the code writes it (above) | never; audit only |

Both Spock compile errors are Spock-specific rules a newcomer can't guess, and both
messages said exactly what to write instead; each cost one round.

Checker time on the Sonnet Raft models (same method, `timing-sonnet.json`): Spock 1.70 s,
1.82 s, 2.38 s; TLC 87.0 s (t3), 45.2 s (t4, the unfaithful model), 42.2 s (t5). t3's TLC
model is twice as slow as the others for the same state graph, so writing style moves TLC
time about 2x too.

## Cost

Opus, 12 trials: 684,736 subagent tokens (Spock 401,789; TLA+ 282,947), about 13 minutes of
agent time. Sonnet, 6 trials: 313,007 tokens (Spock 176,714; TLA+ 136,293), about 6.5
minutes. Spock runs read more (SKILL.md, the RFD, example specs), which is the
~20k-token premium per run. Building the harness, reference models and write-up were extra,
in the coordinating session.

## Deviations and caveats

- **n = 3 per arm per system, and a ceiling.** The table can't show a small gap, and with
  zero modelling errors anywhere it can't show a large one either.
- **Two models.** Opus on both systems, Sonnet on Raft only. Nothing here speaks to Haiku.
- **State count as the fidelity check.** It catches a wrong model only when the error
  changes the reachable state count; a wrong model with the same count would pass.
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

## What this means for Spockular

- **Authoring isn't the blocker.** Given `spock skill`, RFD0001 and the corpus, Opus and
  Sonnet write Spock as reliably as TLA+, in as few or fewer checks. The extra cost is
  10-20k tokens of reading per run. Spock as Spockular's backend doesn't need a
  "translate from TLA+" step for agents.
- **The risk is fidelity, in either language.** The only wrong model in 18 runs checked
  clean and caught the seeded bug. A seeded bug and a clean check don't prove a faithful
  model. What would have caught it: comparing the model's behaviors with the code's, which
  is what Spock's trace validation and generated tests do (run tests from the model against
  the code). Spockular's loop should keep that step, and an agent's model should not be
  trusted on "clean plus one seeded bug" alone.
- **Docs-only controls may hit this ceiling.** An ablation whose control is "agent with
  Spock docs and no skill" should expect the control to write good models on small
  systems; skills will have to show their value on larger ones or on fidelity.
- **Cheap doc fixes for Spock** (agents guessed or tripped on these): match syntax for
  variants with named fields, which methods `Seq` has, comprehensions take one binder,
  ranges may have non-constant bounds, `one_of` must be bound with `let` before matching,
  quantify over a set not an infinite type, and a re-check of an unchanged spec is answered
  from the cache.

## Next experiment, if wanted

A larger system with an unspecified environment, where the agent picks bounds, network and
invariants, would test modelling judgement rather than syntax. Score fidelity there by
comparing each model's behaviors with the code (or a reference) directly, not by state
count alone.

## Files

- `harness/`, `harness2/`: what each agent saw (system 1 and 2), the check wrapper, the
  phase-B diff, the prompt template.
- `reference/`: the author's hidden TLA+ reference models.
- `runs/<id>/`: language, every check with its output and a snapshot of the spec
  (`runs.jsonl`), and the final phase-A and phase-B specs.
