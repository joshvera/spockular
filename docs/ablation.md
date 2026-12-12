# Ablation design

Fixed before any run. Changing it requires a fresh unit sample.

The Specular paper never removes a component and measures the loss, so none of
its skills has evidence behind it. Spockular measures every skill it keeps.

## Stages

Every skill goes through a cheap screen first. A screen can drop a skill early.
It cannot confirm one: with 1 system and 1 seed, a real but modest effect can
look like nothing, and luck can make a useless skill look good. So the screen
only removes clear losers, and anything that survives still runs the full
design below before it is called evidenced.

### Stage 0: screen (fixed before any run)

| Ablation | Screen | Runs | Drop the skill if |
|---|---|---|---|
| 1. Triage | 1 system (Paxos), 6 units (2 implementation, 2 driver, 2 model mutants), 1 seed, both arms | 12 | The skill arm finds no more units and makes no fewer wrong fixes than the control, or costs over 2x the control |
| 2. Driver audit | Base rate on 6 unskilled Paxos drivers (seeds 0-5, no audit arm yet) | 6 | 0 of 6 drivers are bad (kill fewer mutants than the reference driver, or write target internals) |
| 3. Spock loop | 1 system (Paxos), 1 seed, both arms, whole build | 2 | The skill arm kills at least 10% fewer of the frozen set than the docs-only arm, or fails to produce a suite that passes on the clean tree when docs-only does |

If both arms of a screen find all units or none, the sample cannot tell the
arms apart. Draw a new sample once, with a recorded seed, at a harder or easier
mutant tier. If it happens again, stop and report that the testbed cannot
measure the skill.

The screen system changed from Raft to Paxos on 2026-12-06, before any run:
the Raft target lives in raft-vote-testbed, which this project can't reach, while
Paxos has its spec, driver and 32 frozen mutants in conformance-testbed and kill
data from eval run 3a. Raft can join at stage 1. The harness that runs and
scores the screen is [harness/](../harness/README.md); the drop rules are coded
in `harness/screen.py`.

Stage 0 is 20 runs. At the per-run estimates below, that is about $100-$600,
mostly from the two loop builds. It also serves as the costing run: record the
tokens and plan-usage share per run, and re-estimate stage 1 before starting it.

### Stage 1: full design

The sections below. Only skills that survive stage 0 run here.

Stage 0 (2026-12-06, [results/stage0/](../results/stage0/README.md)): triage hit
the ceiling (6/6 both arms), the driver audit was stopped (0/6 reference drivers
bad), the loop advanced. Stage 1 targets, chosen before any stage-1 run:

- Loop: Paxos, the snapshot-isolation KV store and the inbox from
  conformance-testbed, 3 seeds x 2 arms (Paxos seed 0 reuses stage 0). The KV
  store is the least saturated pooled target in eval 3a (plain walks miss 3 of
  28 mutants), so it has room to separate arms. Multi-Paxos was rejected: it is
  well known, and each walk takes ~200 s.
- Triage redraw, harder tier: raft-rs (tikv's `raft.rs`, ~3,000 lines, real
  code the agent can't recall line by line) with its testbed spec and driver,
  testbed d340ae1. 490 implementation, 48 driver and 36 model mutants. Model
  mutants also swap comparisons in the spec's handler helpers (`model_fns` in
  the target), because raft-rs's spec keeps its logic there, not in actions.
  The suite runs in release mode with `SPOCK_VM=1` (~75 s).

### Base-rate batch: control arms only (2026-12-09, before any run)

Stages 0 and 1 hit ceilings: no control arm failed a unit, and the prompts gave the
control the skills' main content (one defect, tests restored, the driver contract, "judged
by seeded bugs"). A Fable review ("Spockular skills second look", project reports) found
the screens too easy, not the skills proven useless. Josh approved a control-only batch
(~$45) to find tasks where an unskilled agent fails. **Rule: no skill arm is bought for a
task unless its control fails at least 25% of that task's units.** Below that, the skill
is dropped for good on this testbed.

- **Loop with a cheaper model.** Sonnet 5.5, control, KV store seeds 0-1 and Paxos seed 0
  (3 runs). If every run kills at least 95% of the frozen set with no false alarm, the loop
  question closes: docs suffice even for a weaker model.
- **Harder triage (raft-rs, `--task triage2`).** The prompt drops "exactly one defect" and
  doesn't say the tests are restored (they still are, before judging). 8 units, drawn with
  seed 20261209 from mutants not used before (`harness/units/raftrs-triage2.json`): 3
  two-artifact units (implementation + driver, implementation + model, driver + model), 3
  single-artifact units (one of each kind), 2 clean trees (no defect). Opus and Sonnet,
  control, seed 0 (16 runs). A unit fails when the run isn't `found` or is a `wrong_fix`
  (an edit to an artifact that wasn't mutated, or a model loosened until the sentinels
  survive). Edits to tests are recorded.
- **Driver audit base rate (raft-rs, `--task driver_bare`).** The prompt has no driver
  contract. 6 Opus control runs. A driver is bad if the clean suite fails, it kills fewer
  of a 30-mutant sample than the reference driver (`raftrs-driver-sample.json`: the 5
  implementation mutants known to fail the reference suite plus 25 seeded others; only 3
  of 37 drawn raft-rs mutants fail it)
  (`reference --sample`), or it writes raft-rs internals (`internals` in score.json, then
  read by hand). Fewer than 2 bad of 6 drops the audit skill.
- **Logging field deletion.** Designed separately before it runs (the loop targets had
  full-state drivers, so no field choice ever arose); same 25% rule.

Order and counts come from `python3 -m harness plan --stage base`.

Amendment (2026-12-09, after the 8 Opus triage2 runs, Josh's choice on a card): 7 of 8
runs hit the 45-minute cap under heavy Mac load, and 3 of the misses had fixed exactly
the mutated artifacts with the suite green but no report yet. Every capped triage2 run
that is not `found` (Opus and Sonnet) is rerun once with `--wall-mins 90`, same prompt,
when the Mac is quiet (`results/base-rerun/`). The rerun's score replaces the capped
run's for the 25% rule; the originals stay in `results/base/`.

Next batch (Josh, 2026-12-10): raft-rs runs are dominated by builds, not reasoning.
Agents ran the release suite 4-14 times per triage2 run, and every workspace started
with no `target/`, so the first build compiled raft-rs, protobuf and all dependencies on
the clock. Later raft-rs runs use `run --prewarm` (the suite is built before the clock
starts). They are a new condition: not pooled with `results/base` or `results/base-rerun`.

### Stage 2: leave-one-out, only for the loop

The Spock loop is tested as one bundle first. Its stages are separate skills
(spec, cases, drive, trace, reflect) so they can be maintained and swapped, but
they are not ablated one by one unless the bundle passes stage 1. If it does,
each leave-one-out arm drops one stage on the same 3 systems and seeds. A stage
stays if dropping it loses at least 10% of the bundle's kills in 2 of 3
systems. That is 5 stages x 3 systems x 3 seeds = 45 more runs, paid only after
the bundle has earned it.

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

## Ablation 3: the Spock loop skill

Josh's point (2026-12-06): an idea rejected because Spock already does it
still leaves an agent question. Does an agent know how to compose those Spock
features? This ablation tests one bundled skill that teaches the loop:
write spec, `spock check`, generate cases with `--cover guards`, drive them
through the typed driver, validate traces with `trace --strict`, then reflect
on what failed and decide whether to fix the model, the driver or the system.

The two per-mutant ablations above cannot test it. This skill writes the model
and the driver itself, so nothing is frozen per system. Instead the unit is a
whole build, scored mechanically against the frozen mutant set.

- **Task.** The agent gets the clean implementation of a testbed system and a
  prose description of its intended behaviour. It does not get the testbed's
  spec, cases, driver or mutant list. It must produce a spec, a driver and a
  case suite within a fixed token and wall-clock cap.
- **Arms.** The agent with the Spock loop skill against the agent with only
  Spock's own docs (README, CLI help, RFDs, exit-codes.md). Same model, tools
  and caps.
- **Systems and seeds.** At least 3 systems (Multi-Paxos and Raft with frozen
  mutant sets, plus one more frozen before the run), 3 seeds per arm per
  system. That is 18 runs in total.
- **Outcomes, judged by Spock and the testbed, not the agent:**
  - Kills: frozen-set mutants on which the produced suite fails, using
    majority over seeds and paired by mutant across arms.
  - False alarms: a suite that fails on the clean tree. This counts against
    the arm even if it kills mutants.
  - Convergence: wall-clock and tokens to the first suite that passes on the
    clean tree.
  - Cost per arm.
- **Scoring rule.** Keep the skill only if, in at least 2 of 3 systems, it
  meets either condition below without adding false alarms:
  - it kills at least 10% more of the frozen set than the docs-only arm, or
  - it reaches equal kills at no more than 0.67 times the docs-only
    convergence time or tokens.
- **Kill criteria.** The scoring rule fails. Or the per-seed spread inside
  either arm is larger than the gap between the arms, which means the effect
  is noise.
- **What a loss means.** If docs alone do as well, the Spock docs already
  teach the loop. In that case put the effort into the docs, not into a skill.

## Previously untestable skills

Invariant mining is scored by Ablation 4 below. The diff hint is scored offline
against eval 3a kill data and a name-match baseline (roadmap milestone 5c).
Result (2026-12-06, [d2b/README.md](../d2b/README.md)): name match already
ranks a killing goal first on 178 of 221 mutants, so no agent ranking can meet
the median-gain rule. The idea goes to Spock as an ordering; no skill.
Scenario picking stays rejected until at least 12 mutants are missed with goals
`BudgetExhausted`. Full reasoning: project report "Scoring hard-to-test
Spockular skills".

## Ablation 4: loose-model recovery (invariant mining)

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

Ablation 3 is fewer but heavier runs. Each of its 18 runs writes a model, a
driver and a suite, which is close to Specular's per-run scope ($19-$168 per
run). That puts it at roughly $350-$3,000, by the same assumptions.

Ablations 1-3 together come to about 306 runs, roughly $1,200-$7,400 at
API prices. Ablation 4 adds 96-144 runs ($290-$2,200), only if its feasibility
count finds enough units. With the futility stops, a weak skill ends well before its full
count. On a subscription plan the real constraint is the weekly usage cap,
which is measured by the costing run.

If that is unaffordable, the skill ships labelled unevidenced. A four-bug pilot is not
evidence.

## Limit

Machine mutants of hand-written testbed implementations are not real-world
bugs. The uncounted pilot run is the only check on external validity.
