# Ablation design

Fixed before any run. Changing it requires a fresh unit sample.

The Specular paper never removes a component and measures the loss, so none of
its skills has evidence behind it. Spockular measures every skill it keeps.

## Units

- Machine mutants only, from the frozen sets in conformance-testbed
  `eval/RULE.md` (Multi-Paxos 73, Raft 68). Triage also uses model and driver
  mutants, so ground truth is which artifact was mutated.
- At least 12 units per system, from at least 2 systems, drawn by a recorded
  seed before any run.
- Each unit runs in both arms with 3 seeds. A unit counts as found in an arm if
  a majority of its seeds find it.
- Public pilot bugs (eliben/raft 5a550b1, rabbitmq/ra f2c771c, raft-rs
  #511/#597/#584) are run and reported but never counted. Models may already
  know them.

## Arms

Spockular with the skill against Spockular without it. Same model, tools, token
cap and wall-clock cap. Nothing else differs. Use an Opus-class model: Specular
found 0 bugs with Haiku 4.5 and 10 of 62 with Sonnet 4.6, so a weak model makes
every skill look useless.

## Blinding

The agent gets the mutated tree with no diff, no mutant name and no notes. The
skill's author does not see the sampled units.

## Outcomes, judged by Spock

- **Found**: a case or trace that fails on the mutant and passes on the clean tree.
- **False alarm**: a claimed bug whose artifact passes on the mutant or fails on the clean tree.
- **Wrong fix** (triage): an edit to an unmutated artifact that turns the run green.
- **Cost**: tokens, dollars and agent wall-clock per unit.

## Scoring rule

Keep a skill only if both hold:

1. It adds at least 2 found units in each of at least 2 systems, or it cuts
   false alarms or wrong fixes by at least half from a baseline of at least 6,
   with no found unit lost.
2. Its median cost per unit is at most 1.5 times the control's.

## Kill criteria

- The scoring rule is not met.
- Futility: after the first 4 units per system, the control finds all of them
  or neither arm finds any.
- The skill arm loses a unit the control finds without a compensating gain of 2.

One run. No re-tuning against the sampled units.

## Ablation 3: loose-model recovery (invariant mining)

The units above use a correct, checked model, so a skill that adds invariants
cannot change any outcome: every replayed state is already a model state that
satisfies the invariants. Invariant mining (M1c) is scored on its own units,
judged by Spock the same way. Full reasoning: project report "Scoring
hard-to-test Spockular skills".

Claim: in a check / compare-with-code / improve loop, an agent with the skill
ends with a spec that kills more implementation mutants than the same loop
without it, with no more false alarms.

### Units, built before any agent run

- Targets with gold invariants in the testbed pool: paxos, two_phase, inbox,
  circbuf, kvs. Multi-Paxos is confirmation only.
- Weaken: delete one `require` conjunct to get a loose model W (operator v1).
  Operator v2, used only if v1 gives too few units: drop one field write.
- Keep W only if (a) `spock check` of W with the gold invariants fails, (b) the
  clean implementation replays green on W, and (c) K_u is non-empty: mutants the
  reference model kills, W alone does not, and W plus gold invariants does
  (3a settings: 10 seeds x 10 walks, <= 60 steps, strict + probes).
- Blind: strip gold invariants, invariant lists, traps derived from the deleted
  guard, comments naming invariants, and git history.
- Minimum: 16 units pooled from >= 3 targets, none more than half. Fewer after
  v2: reject the skill and record the count.

### Arms

Same task prompt, tools and caps in both: "this spec should catch bugs in this
implementation; check it, compare it with the code, improve it". The skill arm
adds the mining skill. The control may fix W by restoring the guard; that is a
legitimate loop outcome the skill must beat.

### Outcomes, judged by Spock

- **Recovered**: the final spec kills at least half of K_u, in a majority of 3 seeds.
- **False alarm**: any clean-implementation walk or probe fails, or a new
  invariant fails `spock check` on the reference model.
- Reported, not deciding: gold implication (`spock check` of W with
  `!(M) || G`), mutation-backed citation validity (a citation is valid if a
  frozen mutant inside its line span is killed by that invariant), vacuity, cost.

### Rule

Keep the skill only if it recovers >= 4 more units than the control (with >= 2
of the gain in each of 2 targets), false alarms <= control + 1, and median cost
per unit <= 1.5x the control's. Futility: after 8 units, stop if the control
recovers >= 7 or neither arm recovers any. One run.

Cost: 16-24 units x 2 arms x 3 seeds = 96-144 runs, $290-$2,200 at the estimate
above; the feasibility count (weaken + filter) needs no agent and runs in 4-10
Mac hours.

## Why not the pilot bugs alone

The unit is the bug, not the seed. With 4 bugs per arm, a one-sided Fisher
exact test gives p = 0.014 for 4/4 vs 0/4, 0.071 for 4/4 vs 1/4, and 0.243 for
3/4 vs 1/4. Paired by bug, a sign test needs at least 5 untied pairs in one
direction (one-sided) or 6 (two-sided). Four public bugs can only detect an
all-or-nothing effect, and they leak.

## Cost

12 units x 2 systems x 2 arms x 3 seeds = 144 agent runs per skill.

Estimate (2026-12-06, assumptions, not measured): with the model and driver
frozen per system, one run is about 30-60 agent turns, roughly 3M cached input,
0.3M cache-write and 50k output tokens. At Opus 5.5 API prices that is about
$3 per run ($15 high end), so $430-$2,200 per skill. If each run also writes
its own model, Specular's $19-$168 per run puts it at $3k-$24k, which is why
models and drivers are frozen per system. A costing run of 4 units measures
the real figure before the first ablation. The futility rule ends a weak skill
at 48 runs. Do not swap in a cheaper model to save cost: Specular found 10 of
62 bugs with Sonnet 4.6 and 0 with Haiku 4.5.

If that is unaffordable, the skill ships labelled unevidenced. A four-bug pilot is not
evidence.

## Limit

Machine mutants of hand-written testbed implementations are not real-world
bugs. The uncounted pilot run is the only check on external validity.
