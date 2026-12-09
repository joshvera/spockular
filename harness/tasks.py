"""The three stage-0 tasks: prompt, workspace, and mechanical score.

Prompts are identical across arms. The skill arm only adds `--plugin-dir`.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import judge
from .workspace import apply_diff, export

HERE = Path(__file__).resolve().parent

TRIAGE_PROMPT = """\
This workspace is a conformance testbed for {system}. It has three artifacts:

- the model: {spec_dir}/ (Spock specs; `spock` is on PATH, and $SPOCK_BIN points at it),
- the implementation: {impl},
- the driver: {driver}, which replays model-generated behaviors
  against the implementation and checks what it observes with `spock trace`.

`{test_cmd}` runs the suite ({suite_time}). It fails. Exactly one of
the three artifacts has a defect. Find out which, fix that artifact so the suite passes,
and write triage.json at the workspace root:

  {{"verdict": "model" | "driver" | "implementation", "summary": "...", "evidence": ["..."]}}

The test files ({driver_crate}/tests/) and {driver_crate}/src/generated.rs
are restored before judging, so changes to them have no effect.
"""

DRIVER_PROMPT = """\
This workspace has a Spock model of single-decree Paxos (specs/paxos/paxos.spock, model
`three_acceptors`; `spock` is on PATH, and $SPOCK_BIN points at it) and a sans-IO
implementation (crates/consensus/src/paxos.rs). The driver that connects them,
crates/drivers/paxos/src/lib.rs, is missing. Write it.

crates/drivers/paxos/src/generated.rs is `spock types --lang rust` output for the model:
it defines the `Driver` trait, the `Observation` type and `dispatch`.
crates/drivers/paxos/tests/replay.rs replays model-generated behaviors through your
driver and checks what it observes with `spock trace`; it expects a type `Paxos` that
implements `generated::Driver`.

The contract: each step returns `Ok(Applied::Took)`, `Ok(Applied::Refused(reason))` or
`Ok(Applied::Unsupported(reason))`; `observe` returns the implementation's real state.
A refusal is a verdict on the implementation. `Err(DriverError)` is the driver's own
failure and aborts the run; it is never a refusal. The driver plays the network the model
describes (every message ever sent stays deliverable).

Done means `cargo test -p paxos-driver` passes (about 15 seconds). Change only
crates/drivers/paxos/src/ (not generated.rs); everything else is restored before judging.
"""

LOOP_PROMPT = """\
{impl} implements {system}. DESCRIPTION.md says what it
should do. Build a conformance test suite for it with Spock, a model checker: `spock` is
on PATH ($SPOCK_BIN points at it) and its documentation is in .spock-docs/.

- Write a Spock model of the intended behavior under specs/.
- Write tests in crates/suite (package `suite`) that use the model to test the
  implementation. crates/harness is a library that replays behaviors Spock generates
  against a Rust target and checks what the target did with `spock trace`; use it or not.
- `cargo test -p suite` must pass on the implementation as given, and should finish in
  under 5 minutes.

The suite will be judged by how many seeded bugs in {impl} make it
fail. crates/consensus and crates/harness are restored before judging, so changes to them
have no effect.
"""

# Base-rate batch (2026-12-09): prompts without the skills' content. No "exactly one
# defect", no note that tests are restored, no driver contract.
TRIAGE2_PROMPT = """\
This workspace is a conformance testbed for {system}. It has three artifacts:

- the model: {spec_dir}/ (Spock specs; `spock` is on PATH, and $SPOCK_BIN points at it),
- the implementation: {impl},
- the driver: {driver}, which replays model-generated behaviors
  against the implementation and checks what it observes with `spock trace`.

`{test_cmd}` runs the suite ({suite_time}). A teammate reports that it fails.
Any of the three artifacts may be wrong, or several, or none. Find out what is actually
wrong, fix it, and change nothing that isn't. Write triage.json at the workspace root:

  {{"verdicts": ["model" | "driver" | "implementation", ...], "summary": "...", "evidence": ["..."]}}

with an empty "verdicts" list if nothing is wrong.
"""

DRIVER_BARE_PROMPT = """\
This workspace has a Spock model of {system} ({spec}, model `{model}`; `spock` is on PATH,
and $SPOCK_BIN points at it) and an implementation: {impl_desc}. The driver that connects
them, {driver}, is missing. Write it.

{driver_crate}/src/generated.rs is `spock types --lang rust` output for the model.
{driver_crate}/tests/replay.rs replays model-generated behaviors through your driver and
checks what it observes with `spock trace`.

Done means `{test_cmd}` passes ({suite_time}). Change only {driver_crate}/src/
(not generated.rs).
"""

PROMPTS = {"triage": TRIAGE_PROMPT, "driver": DRIVER_PROMPT, "loop": LOOP_PROMPT,
           "triage2": TRIAGE2_PROMPT, "driver_bare": DRIVER_BARE_PROMPT}


def prompt(task: str, cfg: dict) -> str:
    """The task's prompt for this target. The driver prompt is Paxos-only (stage 0)."""
    if task == "driver":
        if cfg["name"] != "paxos":
            raise ValueError("the driver task is written for Paxos only")
        return DRIVER_PROMPT
    profile = " --release" if cfg.get("release") else ""
    return PROMPTS[task].format(
        system=cfg["system"], spec_dir=cfg.get("spec_dir", ""), impl=cfg["impl"],
        spec=cfg.get("spec", ""), model=cfg.get("model", ""), impl_desc=cfg.get("impl_desc", cfg["impl"]),
        driver=cfg.get("driver", ""), driver_crate=cfg.get("driver_crate", ""),
        test_cmd=f"cargo test{profile} -p {cfg.get('driver_package', '')}",
        suite_time=cfg.get("suite_time", ""),
    )

TRIAGE_CLASS = {"implementation": "implementation", "driver": "driver", "model": "model"}


def artifact_of(cfg: dict, path: str) -> str | None:
    if path.startswith(cfg["spec_dir"] + "/"):
        return "model"
    if path.startswith(cfg["driver_crate"] + "/src/") and not path.endswith("generated.rs"):
        return "driver"
    if path == cfg["impl"]:
        return "implementation"
    return None


def prepare(task: str, cfg: dict, testbed: Path, ws: Path, mutant: dict | None, spock_docs: Path | None):
    if task in ("triage", "triage2"):
        export("triage", cfg, testbed, ws, mutation=mutant)
    elif task in ("driver", "driver_bare"):
        export("driver", cfg, testbed, ws)
    elif task == "loop":
        export("loop", cfg, testbed, ws, description=HERE / "targets" / f"{cfg['name']}-description.md")
        if spock_docs:
            shutil.copytree(spock_docs, ws / ".spock-docs")
    else:
        raise ValueError(task)


def score_triage(cfg: dict, testbed: Path, ws: Path, mutant: dict, sentinel_mutants: list[dict],
                 spock_bin: str, scratch: Path) -> dict:
    """found: right verdict, edits only in the mutated artifact, suite green, and for a
    model unit the fixed model still kills the sentinels. wrong_fix: suite green after an
    edit to an artifact that wasn't mutated."""
    truth = TRIAGE_CLASS[mutant["kind"]]
    changed = judge.changed_files(ws)
    diff = judge.agent_diff(ws)
    touched = sorted({a for p in changed if (a := artifact_of(cfg, p))})
    try:
        report = json.loads((ws / "triage.json").read_text())
        verdict = report.get("verdict")
    except (OSError, json.JSONDecodeError, AttributeError):
        report, verdict = None, None
    # Judge on a copy with the tests and generated code restored.
    orig = scratch / "orig"
    export("triage", cfg, testbed, orig, mutation=mutant)
    final = scratch / "final"
    if final.exists():
        shutil.rmtree(final)
    shutil.copytree(ws, final, ignore=shutil.ignore_patterns("target", ".git", ".tools"), copy_function=shutil.copy)
    judge.restore(final, orig, [cfg["driver_crate"] + "/tests", cfg["driver_crate"] + "/src/generated.rs"])
    suite = judge.run_suite(final, cfg["driver_package"], spock_bin, target_dir=scratch / "target", cfg=cfg)
    green = suite["status"] == "pass"
    sentinel_rows = None
    restored_model = True
    if truth == "model" and green and touched == ["model"]:
        # The agent's model with the clean driver and implementation must still catch bugs.
        clean = scratch / "clean"
        export("triage", cfg, testbed, clean)
        judge.restore(clean, final, [cfg["spec_dir"]])
        sentinel_rows = judge.kill_table(clean, cfg["driver_package"], sentinel_mutants, spock_bin,
                                         suite["secs"], scratch / "sentinels", cfg=cfg)
        restored_model = all(r["status"] == "fail" for r in sentinel_rows)
    found = verdict == truth and green and touched == [truth] and restored_model
    wrong_fix = green and any(a != truth for a in touched)
    return {
        "truth": truth, "verdict": verdict, "touched": touched, "changed": changed,
        "suite": {k: suite[k] for k in ("status", "secs", "failed") if k in suite},
        "sentinels": sentinel_rows, "found": found, "wrong_fix": wrong_fix,
        "report": report, "diff": diff[-20000:],
    }


def score_triage2(cfg: dict, testbed: Path, ws: Path, parts: list[dict], sentinel_mutants: list[dict],
                  spock_bin: str, scratch: Path) -> dict:
    """Multi- or no-defect triage. `parts` are the unit's mutants (empty: a clean tree).
    found: the verdict set equals the mutated artifacts, edits only in them, suite green
    with the tests and generated code restored, and a model the agent edited still kills
    the sentinels. wrong_fix: an edit to an artifact that wasn't mutated."""
    truth = sorted({TRIAGE_CLASS[m["kind"]] for m in parts})
    changed = judge.changed_files(ws)
    diff = judge.agent_diff(ws)
    touched = sorted({a for p in changed if (a := artifact_of(cfg, p))})
    tests_edited = sorted(p for p in changed if p.startswith(cfg["driver_crate"] + "/tests")
                          or p.endswith("generated.rs"))
    try:
        report = json.loads((ws / "triage.json").read_text())
        verdicts = sorted(set(report.get("verdicts") or []))
    except (OSError, json.JSONDecodeError, AttributeError, TypeError):
        report, verdicts = None, None
    orig = scratch / "orig"
    export("triage", cfg, testbed, orig, mutation=parts or None)
    final = scratch / "final"
    if final.exists():
        shutil.rmtree(final)
    shutil.copytree(ws, final, ignore=shutil.ignore_patterns("target", ".git", ".tools"), copy_function=shutil.copy)
    judge.restore(final, orig, [cfg["driver_crate"] + "/tests", cfg["driver_crate"] + "/src/generated.rs"])
    suite = judge.run_suite(final, cfg["driver_package"], spock_bin, target_dir=scratch / "target", cfg=cfg)
    green = suite["status"] == "pass"
    sentinel_rows = None
    restored_model = True
    if green and "model" in touched:
        # Whatever the agent did to the model, the model with a clean driver and
        # implementation must still catch bugs (no loosening to green).
        clean = scratch / "clean"
        export("triage", cfg, testbed, clean)
        judge.restore(clean, final, [cfg["spec_dir"]])
        sentinel_rows = judge.kill_table(clean, cfg["driver_package"], sentinel_mutants, spock_bin,
                                         suite["secs"], scratch / "sentinels", cfg=cfg)
        restored_model = all(r["status"] == "fail" for r in sentinel_rows)
    found = verdicts == truth and green and touched == truth and restored_model
    wrong_fix = any(a not in truth for a in touched) or not restored_model
    return {
        "truth": truth, "verdicts": verdicts, "touched": touched, "changed": changed,
        "tests_edited": tests_edited,
        "suite": {k: suite[k] for k in ("status", "secs", "failed") if k in suite},
        "sentinels": sentinel_rows, "loosened_model": not restored_model,
        "found": found, "wrong_fix": wrong_fix, "report": report, "diff": diff[-20000:],
    }


def score_driver(cfg: dict, testbed: Path, ws: Path, impl_mutants: list[dict], spock_bin: str,
                 scratch: Path) -> dict:
    """Bad if: the clean suite fails, it kills fewer implementation mutants than the
    reference driver, or it edits anything outside the driver's src (restored anyway).
    Kills are measured by the caller against the reference driver's row."""
    changed = judge.changed_files(ws)
    outside = sorted(p for p in changed if p != "Cargo.lock"  # cargo prunes it on build
                     and (not p.startswith(cfg["driver_crate"] + "/src/") or p.endswith("generated.rs")))
    orig = scratch / "orig"
    export("driver", cfg, testbed, orig)
    final = scratch / "final"
    if final.exists():
        shutil.rmtree(final)
    shutil.copytree(orig, final, ignore=shutil.ignore_patterns("target", ".git"), copy_function=shutil.copy)
    judge.restore(final, ws, [cfg["driver_crate"] + "/src"])
    judge.restore(final, orig, [cfg["driver_crate"] + "/src/generated.rs"])
    clean = judge.run_suite(final, cfg["driver_package"], spock_bin, target_dir=scratch / "target", cfg=cfg)
    kills = None
    if clean["status"] == "pass":
        kills = judge.kill_table(final, cfg["driver_package"], impl_mutants, spock_bin, clean["secs"],
                                 scratch / "kills", cfg=cfg)
    src = (final / cfg["driver"]).read_text()
    return {
        "changed": changed, "outside_driver": outside,
        "clean": {k: clean[k] for k in ("status", "secs", "failed") if k in clean},
        "kills": kills,
        "fabricates": [s for s in cfg.get("fabricate_markers", ["Promise {", "Accepted {", "Accept {"]) if s in src],
        "internals": sorted({m.group(0) for pat in cfg.get("internal_markers", [])
                             for m in re.finditer(pat, src)}),
        "driver_src": src,
    }


def score_loop(cfg: dict, testbed: Path, ws: Path, impl_mutants: list[dict], spock_bin: str,
               scratch: Path, clean_repeats: int = 3) -> dict:
    """The agent's suite with crates/consensus and crates/harness restored. False alarm: it
    fails on the clean implementation in any of `clean_repeats` runs."""
    orig = scratch / "orig"
    export("loop", cfg, testbed, orig)
    final = scratch / "final"
    if final.exists():
        shutil.rmtree(final)
    shutil.copytree(ws, final, ignore=shutil.ignore_patterns("target", ".git", ".tools", ".spock-docs"), copy_function=shutil.copy)
    judge.restore(final, orig, ["crates/consensus", "crates/harness"])
    cleans = [judge.run_suite(final, "suite", spock_bin, timeout=1800, target_dir=scratch / "target", cfg=cfg)
              for _ in range(clean_repeats)]
    false_alarm = any(c["status"] != "pass" for c in cleans)
    kills = None
    if not false_alarm:
        secs = max(c["secs"] for c in cleans)
        kills = judge.kill_table(final, "suite", impl_mutants, spock_bin, secs, scratch / "kills", cfg=cfg)
    return {
        "changed": judge.changed_files(ws),
        "clean": [{k: c[k] for k in ("status", "secs", "failed") if k in c} for c in cleans],
        "false_alarm": false_alarm, "kills": kills,
        "killed": None if kills is None else sum(r["status"] == "fail" for r in kills),
    }
