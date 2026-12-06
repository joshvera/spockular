---
name: triage
description: Decide who is at fault when a Spock conformance run fails (spock trace rejects a run, a replay test fails, a refusal is judged wrong) - the model, the driver or harness, or the system under test - and fix only that artifact. Use before editing anything in response to a failing spock trace, spock check or model-driven replay test.
---

# Triage a failing Spock run

**Status: unevidenced.** Spockular keeps this skill only if it passes
docs/ablation.md (Ablation 1). Follow it; don't cite it as proven.

A conformance run has three artifacts, and a failure means at least two of them
disagree:

- **model**: the `.spock` spec. It can be too strict (forbids what the system
  should do) or too loose (allows what it shouldn't).
- **driver / harness / log**: the code that feeds the model's inputs to the
  system and reports what the system did (observations, refusals, log lines).
- **system**: the implementation under test.

The fix belongs to the artifact that disagrees with the **intended behavior**,
not to whichever is easiest to change. A failing run can always be made green
by loosening the model or the comparison. That is the one fix you never make
without evidence that the model was wrong.

## Steps

### 1. Reproduce and read the failure exactly

Run the failing test or `spock trace` and keep the full output. Note, for the
first failing witness or line:

- **kind**: `no behavior matches line N` (an observation or step the model
  rejects), a refused input the model enables (strict mode), a taken input the
  model doesn't take, an invariant or step property violated (exit 12/13), a
  driver error, or a panic;
- **step**: the action and arguments, and the state before it;
- **direction**: did the system do *more* than the model allows (took a step,
  wrote a value) or *less* (refused, wrote nothing)?
- **fields**: which observed fields disagree, and with what.

Check whether **every** witness fails, including the shortest ones and the
initial state. Failures everywhere, or on fields the system doesn't compute
(network sets, message logs the driver keeps), point at the driver. Failures on
one guard or one write point at that action's model text or code.

### 2. Get the model's own verdict

Run `spock check` on the model (the model the tests use, and the larger one if
there is one). An invariant violation or deadlock means the model is wrong on
its own terms, before any system is involved. A model that checks clean can
still be wrong: keep going.

### 3. Hold three hypotheses, with evidence for each

For the failing step, write down what each artifact says should happen:

- **model**: read the action's `require`s and writes. Which guard or write
  decides this step?
- **system**: read the code path for that input. What does it check and write?
- **driver**: read the dispatch, the environment it plays (message sets,
  delivery), and `observe`. Does it pass the arguments through unchanged, and
  report the system's real state, not a default or a copy of the input?

Then compare each with the **intended behavior** (the protocol description,
doc comments, the invariants' meaning). The faulty artifact is the one that
disagrees with the intent. When two artifacts agree with each other and with
the intent, the third is wrong.

Signals:

| Evidence | Points at |
|---|---|
| `spock check` fails, or a guard contradicts the protocol's rule (`==` where the rule says "no two", a missing `require` the rule states) | model |
| Observation is empty, default or constant; every witness fails; environment-only fields wrong; refusal reasons that come from the driver's own bookkeeping | driver |
| Code's condition or write differs from both the model and the intent at the failing step | system |

### 4. Fix one artifact, minimally

Change only the faulty artifact, and only what the evidence names. Don't edit
the tests or generated code.

If the fix is to the **model**, prove it didn't just get looser:

1. `spock check` still passes with every invariant.
2. Break the system on purpose in a scratch copy (flip a comparison in the code
   path you studied, or make a refusal unconditional) and confirm the suite
   still fails. If your fixed model accepts a broken system, it is too loose.

If the fix is to the **driver**, confirm it reports the system's state, not
the model's: nothing the model predicts may be copied into an observation.

### 5. Re-run everything and report

Run the whole suite, not only the failing test. Then report the verdict with
the evidence: the failing line, the model text, the code line, and why the
other two artifacts are right.
