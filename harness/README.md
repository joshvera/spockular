# Run harness

Runs one agent arm on one unit and scores it with Spock, never with the agent's own
claims. Stage 0 of [docs/ablation.md](../docs/ablation.md) on the Paxos target of
[conformance-testbed](https://github.com/joshvera/conformance-testbed).

Python 3.10+, stdlib only. Needs `cargo`, `git`, `claude` (Claude Code), and a `spock`
built from the commit pinned in `targets/paxos.json`.

```console
$ python3 -m harness plan                    # the stage-0 run list
$ python3 -m harness --spock $SPOCK reference   # the reference driver's kill table
$ python3 -m harness --spock $SPOCK run --task triage --unit paxos-003 --arm skill
$ python3 -m harness screen                  # apply the stage-0 drop rules
```

`--agent oracle` (applies the known fix) and `--agent noop` (changes nothing) check the
judge at no cost: an oracle triage run must score `found`, a no-op run must not.

## Tasks

| Task | Workspace | Agent does | Judged by |
|---|---|---|---|
| triage | spec, driver, implementation, one of them mutated; the suite fails | find the faulty artifact, fix it, write `triage.json` | right verdict, edits only in the mutated artifact, suite green with tests restored; a model fix must still kill 4 sentinel implementation mutants |
| driver | spec, implementation, `generated.rs`, tests; driver missing | write the driver | clean suite passes; kills of the 32 frozen implementation mutants vs the reference driver (27); edits outside the driver |
| loop | implementation, `DESCRIPTION.md`, Spock docs, the replay library; no spec, driver or tests | build a spec and a suite | suite passes on the clean implementation 3 times; kills of the 32 frozen implementation mutants |

Both arms get the same prompt (`tasks.py`), model, tools, caps (`CAPS` in
`__main__.py`) and sandbox. The skill arm adds `--plugin-dir plugins/<skill>`.

`run --prewarm` builds the suite's tests in the workspace (`cargo test --no-run`, with
the agent's environment and the target's profile) before the clock starts, so the agent
pays only for rebuilding what it edits. Its time and status go in `score.json` as
`prewarm`. Prewarmed runs aren't comparable with cold ones: don't pool them.

## Isolation

- Workspaces are copies of the testbed at a pinned commit, cut to what the task needs,
  with no `eval/`, xtask, golden pins, git history, or cargo-mutants markers.
- Each workspace lives in its own temp directory while the agent runs, outside the runs
  tree that holds other units' answers.
- `claude -p` runs with only the run's settings file, no MCP servers, no web tools, and
  Claude Code's sandbox: shell commands can't use the network or read this repo, the
  testbed checkout, the cache, the runs tree or `~/github`. The Read tool has matching
  deny rules.
- After the run, `agent.audit` voids it if the sandbox was off, a tool call named one of
  those paths, or a non-builtin plugin the arm shouldn't have was loaded. Void runs are
  rerun, never scored.

The sandbox needs macOS (Seatbelt) or Linux with bubblewrap and socat. Without them
Claude Code runs unsandboxed and the harness voids the run.

## Units

`units/paxos-mutants.json` freezes the mutant sets (implementation from the testbed's
`eval/mutants/paxos.json`, driver from cargo-mutants 27.1.0, model from `mutants.py`).
`units/paxos-triage-stage0.json` is the seeded draw: each kind's ids are shuffled with
the seed and taken in order until 2 qualify (the suite must fail on them). Every mutant
tried is recorded.
