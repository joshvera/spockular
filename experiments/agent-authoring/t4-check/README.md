# Does checking against the code catch t4's wrong model?

Follow-up to RESULTS.md (Dec 6 2026). Run t4 (Sonnet, TLA+) wrote a Raft model that checked
clean and caught the seeded bug, but was wrong: on a Vote with a higher term it kept
`votedFor`, where the code's `observe_term` resets it. Question: would Spockular's
model-vs-code steps have caught it?

## Setup

- `good.spock`: run t1's final phase-A model (Sonnet, Spock; 326,997 states, 5,058,832
  transitions, depth 21, same as the reference).
- `wrong.spock`: the same file with t4's mistake ported (the `voted_for` update dropped from
  `recv_vote`). It has 341,421 states and 5,248,984 transitions, exactly t4's TLA+ numbers,
  so it is the same wrong state graph.
- `sim/`: a Rust harness around the experiment's Raft code (`harness/impl`). Random mode
  runs the code under the SYSTEM.md environment (3 nodes, timeouts below term 2, one append,
  any earlier message delivered to any eligible node) and logs each step as a `spock trace`
  line. Replay mode runs a `spock check --cases` case on the code, trying every choice of
  delivered message (the model chooses messages inside `recv_rv`/`recv_vote`, so a case's
  inputs don't say which).
- Spock: joshvera/spock ce67439, as in the experiment.

## 1. Trace validation of random code runs (`tv.sh`)

Each run's log is checked with `spock trace` against both models. Fields logged: `node` =
each node's role, term, voted_for, votes, log; `thin` = without voted_for; `full` = node
state plus the network.

| Fields | Steps per run | Runs | Good model false alarms | Wrong model rejected |
|---|---|---|---|---|
| full | 40 | 100 | 0 | 12 (12%) |
| node | 40 | 100 | 0 | 12 (12%) |
| node | 20 | 300 | 0 | 41 (14%) |
| node | 80 | 300 | 0 | 43 (14%) |
| node | 200 | 300 | 0 | 43 (14%) |
| thin | 40 | 100 | 0 | 5 (5%) |
| thin | 20 | 300 | 0 | 6 (2%) |
| thin | 80 | 300 | 0 | 17 (6%) |
| thin | 200 | 300 | 0 | 17 (6%) |

With voted_for in the log, about 1 run in 7 exposes the mistake, so ~20 random runs catch it
with 95% probability; without it, ~50 runs. Rejection saturates by 20-80 steps because
terms stop at 2. No false alarm in 1,900 checks of the correct model.

## 2. Tests generated from the wrong model (`gt.py`)

`spock check --cover guards,conditions,writes --cases cases-wrong wrong.spock` gives 89
cases (4 action, 6 guard, 79 write). Each was replayed on the code (inputs the case expects
refused are environment refusals, so the harness skips them) and every resulting trace
checked with `spock trace`.

| Family | Cases | Catch the mistake |
|---|---|---|
| actions | 4 | 0 |
| guards | 6 | 0 |
| writes | 79 | 5 |

The 5 catching cases all target the `higher` branch of `recv_vote` (keep the old term, or
always take the else branch of the role/votes/term choice). Their witnesses go through a
Vote with a higher term, where the code resets voted_for and the wrong model doesn't. Each
has one message choice, so any driver catches it. The correct model accepts every
replayed case (0 false alarms).

## Answer

Yes, both model-vs-code checks catch t4's mistake, and cheaply:
- random runs checked with `spock trace` catch it within a few dozen runs, faster when logs
  record voted_for;
- generated tests catch it only with `--cover writes`; the actions and guards cases alone
  miss it.

So a Spockular loop that keeps one of these steps would not have accepted t4's model.
Two limits: this is one mistake on one small system, and the model's message choice is
internal, so replaying cases needed a harness that tries every delivery (a model with the
message as an action argument would make cases directly drivable).

## Reproduce

```
cd sim && cargo build --release && cd ..
SPOCK_BIN=/path/to/spock ./tv.sh node 40 100
SPOCK_BIN=/path/to/spock python3 gt.py cases-wrong gt-wrongcases.json
```
(`tv.sh` and `gt.py` expect `sim/target/release/sim` and write traces under `traces/` and `/tmp/rp/`.)
