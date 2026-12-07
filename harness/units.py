"""Seeded unit sampling. Same seed, same units.

Each kind's mutant ids are sorted, shuffled with `random.Random(f"{seed}:{kind}")`, and
tried in that order; the first `k` that qualify are the units. Every mutant tried is
recorded with why it was taken or skipped, so the draw can be audited.

A triage unit qualifies when the blinded triage workspace with that mutant compiles and the
reference suite fails on it: there must be a failure to triage.
"""

from __future__ import annotations

import json
import random
import shutil
from pathlib import Path

from .judge import run_suite
from .workspace import export


def order(ids: list[str], seed: int, kind: str) -> list[str]:
    ids = sorted(ids)
    random.Random(f"{seed}:{kind}").shuffle(ids)
    return ids


def qualify_triage(cfg: dict, testbed: Path, mutant: dict, scratch: Path, spock_bin: str) -> dict:
    ws = export("triage", cfg, testbed, scratch / "ws", mutation=mutant)
    r = run_suite(ws, cfg["driver_package"], spock_bin, target_dir=scratch / "target", cfg=cfg)
    shutil.rmtree(ws)
    ok = r["status"] == "fail"
    return {"id": mutant["id"], "qualifies": ok, "suite": r["status"], "failed": r.get("failed", []),
            "secs": r["secs"]}


def sample_triage(cfg: dict, testbed: Path, mutants: list[dict], seed: int, per_kind: dict[str, int],
                  scratch: Path, spock_bin: str) -> dict:
    by_id = {m["id"]: m for m in mutants}
    tried, units = [], []
    for kind, k in per_kind.items():
        ids = [m["id"] for m in mutants if m["kind"] == kind]
        taken = 0
        for mid in order(ids, seed, kind):
            if taken == k:
                break
            q = qualify_triage(cfg, testbed, by_id[mid], scratch, spock_bin)
            q["kind"] = kind
            tried.append(q)
            if q["qualifies"]:
                units.append({"id": mid, "kind": kind})
                taken += 1
        if taken < k:
            raise RuntimeError(f"only {taken} {kind} mutants qualify, need {k}")
    return {"task": "triage", "target": cfg["name"], "seed": seed, "per_kind": per_kind,
            "units": units, "tried": tried}


def sentinels(cfg: dict, testbed: Path, mutants: list[dict], seed: int, k: int, scratch: Path,
              spock_bin: str) -> dict:
    """k implementation mutants the clean reference suite kills, drawn like units. Triage
    uses them to tell a restored model from one loosened until the suite passes."""
    by_id = {m["id"]: m for m in mutants}
    ids = [m["id"] for m in mutants if m["kind"] == "implementation"]
    picked, tried = [], []
    for mid in order(ids, seed, "sentinel"):
        if len(picked) == k:
            break
        q = qualify_triage(cfg, testbed, by_id[mid], scratch, spock_bin)
        tried.append(q)
        if q["qualifies"]:
            picked.append(mid)
    return {"seed": seed, "ids": picked, "tried": tried}


def save(obj: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1) + "\n")
