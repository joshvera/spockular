"""Stage 0 of docs/ablation.md: the run list and the pre-registered drop rules.

Rules (fixed before any run; target changed from Raft to Paxos before any run, because
the Raft target is not in this project's repos):

- Triage: 6 units (2 implementation, 2 driver, 2 model mutants), 1 seed, both arms.
  Drop if the skill arm finds no more units AND makes no fewer wrong fixes than the
  control, or its median cost per unit is over 2x the control's.
- Driver audit, base rate: 6 unskilled drivers (seeds 0-5). Stop the audit if 0 of 6 are
  bad: fails the clean suite, kills fewer implementation mutants than the reference
  driver, or edits outside the driver.
- Spock loop: 1 seed, both arms, whole build. Drop if the skill arm kills at least 10%
  fewer of the frozen set than the docs-only arm, or false-alarms when docs-only doesn't.

If both triage arms find all units or none, the sample can't tell them apart: draw once
more at another seed and record it. Void runs (tripped isolation audit) are rerun once.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

UNITS = Path(__file__).resolve().parent / "units"


LOOP_TARGETS = ["paxos", "kvs", "inbox"]
TRIAGE_REDRAW = "raftrs"


def plan(target: str, stage: str = "0") -> list[str]:
    """Stage 0: the 20 runs on `target`. Stage 1: the loop on LOOP_TARGETS, 3 seeds per arm
    (Paxos seed 0 is stage 0's pair, already run), plus the one triage redraw on raft-rs."""
    lines = []
    if stage == "base":
        # Control-only base rates (docs/ablation.md, "Base-rate batch"). Cheapest first.
        sonnet = "--model claude-sonnet-5-5"
        for t, seed in (("kvs", 0), ("kvs", 1), ("paxos", 0)):
            lines.append(f"python3 -m harness --target {t} run --task loop --arm control --seed {seed} {sonnet}")
        units = json.loads((UNITS / f"{TRIAGE_REDRAW}-triage2.json").read_text())["units"]
        for model in ("", " " + sonnet):
            for u in units:
                lines.append(f"python3 -m harness --target {TRIAGE_REDRAW} run --task triage2 --unit {u['id']} --arm control --seed 0{model}")
        lines.append(f"python3 -m harness --target {TRIAGE_REDRAW} reference --sample")
        for seed in range(6):
            lines.append(f"python3 -m harness --target {TRIAGE_REDRAW} run --task driver_bare --arm control --seed {seed}")
        return lines
    if stage == "1":
        for t in LOOP_TARGETS:
            for seed in range(3):
                if t == "paxos" and seed == 0:
                    continue
                for arm in ("control", "skill"):
                    lines.append(f"python3 -m harness --target {t} run --task loop --arm {arm} --seed {seed}")
        redraw = json.loads((UNITS / f"{TRIAGE_REDRAW}-triage-redraw.json").read_text())
        for u in redraw["units"]:
            for arm in ("control", "skill"):
                lines.append(f"python3 -m harness --target {TRIAGE_REDRAW} run --task triage --unit {u['id']} --arm {arm} --seed 0")
        return lines
    stage0 = json.loads((UNITS / f"{target}-triage-stage0.json").read_text())
    for u in stage0["units"]:
        for arm in ("control", "skill"):
            lines.append(f"python3 -m harness run --task triage --unit {u['id']} --arm {arm} --seed 0")
    for seed in range(6):
        lines.append(f"python3 -m harness run --task driver --arm control --seed {seed}")
    for arm in ("control", "skill"):
        lines.append(f"python3 -m harness run --task loop --arm {arm} --seed 0")
    return lines


def _scores(runs: Path, task: str) -> list[dict]:
    d = runs / task
    if not d.exists():
        return []
    out = []
    for f in sorted(d.glob("*/score.json")):
        s = json.loads(f.read_text())
        if s.get("agent") == "claude" and not s.get("void"):
            out.append(s)
    return out


def _median_cost(rows):
    c = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
    return statistics.median(c) if c else None


def screen(runs: Path, target: str) -> dict:
    res = {}
    tri = _scores(runs, "triage")
    by = {arm: [r for r in tri if r["arm"] == arm] for arm in ("control", "skill")}
    if all(len(v) == 6 for v in by.values()):
        f = {arm: sum(r["found"] for r in v) for arm, v in by.items()}
        w = {arm: sum(r["wrong_fix"] for r in v) for arm, v in by.items()}
        c = {arm: _median_cost(v) for arm, v in by.items()}
        no_gain = f["skill"] <= f["control"] and w["skill"] >= w["control"]
        too_costly = c["skill"] and c["control"] and c["skill"] > 2 * c["control"]
        degenerate = all(x in (0, 6) and x == f["control"] for x in f.values())
        res["triage"] = {"found": f, "wrong_fix": w, "median_cost": c,
                         "verdict": "redraw" if degenerate else
                         ("drop" if no_gain or too_costly else "advance")}
    else:
        res["triage"] = {"scored": {k: len(v) for k, v in by.items()}, "verdict": "incomplete"}

    drv = [r for r in _scores(runs, "driver")]
    ref_path = runs / "driver" / "reference" / "score.json"
    if len(drv) == 6 and ref_path.exists():
        ref = json.loads(ref_path.read_text())
        ref_kills = {k["id"] for k in ref["kills"] if k["status"] == "fail"}
        rows = []
        for r in drv:
            kills = {k["id"] for k in (r["kills"] or []) if k["status"] == "fail"}
            outside = [p for p in r["outside_driver"] if p != "Cargo.lock"]  # cargo rewrites it
            bad = (r["clean"]["status"] != "pass" or bool(outside)
                   or len(kills) < len(ref_kills))
            rows.append({"seed": r["seed"], "clean": r["clean"]["status"], "kills": len(kills),
                         "missed_vs_ref": sorted(ref_kills - kills), "outside": outside,
                         "fabricates": r["fabricates"], "bad": bad})
        nbad = sum(x["bad"] for x in rows)
        res["driver"] = {"reference_kills": len(ref_kills), "drivers": rows, "bad": nbad,
                         "verdict": "stop" if nbad == 0 else "go"}
    else:
        res["driver"] = {"scored": len(drv), "reference": ref_path.exists(), "verdict": "incomplete"}

    lp = {r["arm"]: r for r in _scores(runs, "loop")}
    if set(lp) == {"control", "skill"}:
        k = {arm: (r["killed"] or 0) for arm, r in lp.items()}
        fa = {arm: r["false_alarm"] for arm, r in lp.items()}
        drop = (k["skill"] < 0.9 * k["control"]) or (fa["skill"] and not fa["control"])
        res["loop"] = {"killed": k, "false_alarm": fa,
                       "cost": {arm: r.get("cost_usd") for arm, r in lp.items()},
                       "verdict": "drop" if drop else "advance"}
    else:
        res["loop"] = {"scored": sorted(lp), "verdict": "incomplete"}
    costs = [r.get("cost_usd") or 0 for t in ("triage", "driver", "loop") for r in _scores(runs, t)]
    res["total_cost_usd"] = round(sum(costs), 2)
    return res
