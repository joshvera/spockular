# Model widening from implementation coverage (unevidenced)

Status: guidance, not an evidenced skill. It has not run the ablation in
[../docs/ablation.md](../docs/ablation.md).

Purpose: decide what to add to a Spock model next, when walks and probes pass but
the system's own tests still kill mutants the model's tests miss. The exact part
is a tool: conformance-testbed `eval/gapmap/gapmap.py` (method and results in
`eval/gapmap/GAPMAP.md`). It charges every piece of code the walks never run to
the decision that guards it, and groups those pieces into features by which
reference tests reach them. The agent's part is what the tool cannot do: name the
feature, judge what modelling it costs, and choose.

## Inputs

- Implementation coverage under the model's walks and probes (`--walk`), and under
  a reference workload that is known to matter, usually the system's own tests
  (`--ref`, plus `pertest.py` for features).
- Optionally, mutants with reference kills and walk kills, so stake is counted in
  mutants rather than lines.

## Loop

1. **Map.** Run `gapmap.py`. Read `kill_features` when killing tests exist, else `features` (ranked by stake), then each top
   feature's frontiers: their decisions (`head`), concepts marked absent from the
   spec, and `via` (helpers reached only through this frontier).
2. **Separate reach from infection, by killing test.** A stake mutant in
   `reached_unkilled` runs under the walks, but that does not make it an
   observation gap. On raft-rs, most such mutants die only in tests that turn on
   a feature or `Config` value the model lacks (conf changes, a pinned
   `disable_proposal_forwarding`), so they are width one level down. Run
   `killtests.py` and map with `--kills` and `--pinned`. A reached mutant whose
   killing tests share a group with unreached mutants goes with that feature. A
   mutant tagged with a pinned field goes to a config matrix (model constants
   driving the driver's `Config`). Only what is left is observation or aiming.
3. **Name and merge.** Feature labels come from test names and are rough, and one
   concept can be split over several groups (read index, snapshots on raft-rs).
   Merge groups that are one modelling concept, and name each in the system's
   terms.
4. **Classify the cost** of each candidate, cheapest first:
   - a constant or config flag the model already has a place for (`CHECK_QUORUM`);
   - a new input that the driver can call (`tick`);
   - new state on an existing record (an uncommitted-size counter);
   - a new message kind or protocol phase (snapshots, read index, conf changes).
5. **Choose** by stake over cost, and say both. A feature with a large stake that
   needs a new protocol phase can lose to two cheap ones. State the trade-off. Don't
   just take the top row.
6. **Widen** the spec and the driver together. The driver must expose the new input,
   or probes cannot try it.
7. **Re-map.** The chosen features' stake should fall to near zero, and no
   other feature should rise. If a feature's stake does not move, the widening
   missed the decision its frontiers name. Read them again.
8. **Then judge kills.** Reach is not detection. Run the mutants on the widened
   model, and send stake that moved into `reached_unkilled` to step 2.

## Rules

- Never widen to cover a frontier whose code no reference test reaches (dead
  code or code only a test helper reaches).
- One gap can cause another through state: dropping an early protocol step
  leaves every later step's code unreached, and the map lists each as its own
  frontier. Before modelling a downstream feature, check whether an upstream one
  explains it.
- Keep each widening a separate commit with its map before and after, so the next
  agent can see what each change bought.

## How it could be scored

Knock-out units: take a target whose model covers its implementation, delete one
feature from spec and driver together, and ask the agent to restore it from the
map alone. Score whether the restored model closes the knocked-out feature's
stake. The Multi-Paxos action knock-outs in `GAPMAP.md` are too easy for this,
because a plain list of uncovered functions finds them. Units need to remove a
branch or a config inside an action. The control arm is the same agent with the
raw coverage report and no map.
