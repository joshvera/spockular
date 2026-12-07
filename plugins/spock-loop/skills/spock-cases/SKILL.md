---
name: spock-cases
description: Stage 2 of the Spock loop - generate test inputs from a Spock model with spock check --cover and spock walk. Use when choosing which behaviors a model-driven suite should replay.
---

# cases: generate the inputs

All cases are inputs only: an action and its arguments per step, each expected
to be taken or refused. Expected states are never copied into a test; `spock
trace` judges the observations.

1. **Shortest behavior per action**:
   `spock check spec.spock --model M --cover actions --json`. Any action listed
   as not reached means the model can't take it: fix the model.
2. **Guards** (`--cover guards`): for each `require` (and each part of a
   conjunction), a state where that guard alone disables the input, then the
   input. These catch a system that accepts what it should refuse.
3. **Writes** (`--cover writes`): for each action, a state where a plausible
   wrong write (off by one, max for min, an update left out) would differ.
   These catch a system that takes the right step but records the wrong thing.
4. **Conditions** (`--cover conditions`) when a guard has `||`.
5. Combine: `--cover actions,guards,writes` finds all in one search. With
   `--cases DIR` each goal's case is written to DIR (`goals.json` lists every
   goal with its status); `spock cases check DIR` re-checks them later.
6. **Random walks** for depth: `spock walk spec.spock --model M --seed S
   --steps K --json`, a fixed list of seeds. Same seed, same walk.
7. **Probes.** In every state a replay reaches, try every input the model's
   types allow (`Action::all()` in the generated Rust). A refused input must be
   one the model disables there; a taken one must be a model step. Probes find
   bugs no single goal targets, and they are cheap.

Budget: generation is a model-checking search. If it is slow, shrink the
model, not the families.
