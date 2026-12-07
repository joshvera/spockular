"""Mutant sets for agent units, frozen to JSON before any agent run.

Three kinds, so triage has a ground truth for "which artifact is wrong":

- implementation: the testbed's frozen cargo-mutants set (eval/mutants/TARGET.json);
- driver: cargo-mutants 27.1.0 on the driver's lib.rs, listed with `--list --diff --json`;
- model: a small spec mutator below (relational operator swap, deleted `require`, dropped
  field write), applied only inside `action` bodies.

Every mutant is {"id", "kind", "file", "name", "diff"}. Which of them make the reference
suite fail is decided later, per unit, by `units.qualify`.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .workspace import unified_diff


def impl_mutants(cfg: dict, testbed: Path) -> list[dict]:
    data = json.loads((testbed / cfg["impl_mutants"]).read_text())
    out = []
    for m in data["mutants"]:
        if not m.get("viable", True):
            continue
        out.append({
            "id": m["id"], "kind": "implementation", "file": data["file"],
            "name": m["name"], "diff": m["change"]["diff"],
        })
    return out


def driver_mutants(cfg: dict, testbed: Path) -> list[dict]:
    res = subprocess.run(
        ["cargo", "mutants", "--list", "--diff", "--json", "-f", cfg["driver"],
         "-p", cfg["driver_package"]],
        cwd=testbed, check=True, capture_output=True, text=True,
    )
    out = []
    for i, m in enumerate(json.loads(res.stdout)):
        out.append({
            "id": f"{cfg['name']}-driver-{i:03d}", "kind": "driver", "file": m["file"],
            "name": m["name"], "diff": m["diff"],
        })
    return out


REL = [(" >= ", " > "), (" > ", " >= "), (" <= ", " < "), (" < ", " <= "), (" == ", " != "), (" != ", " == ")]


def _action_spans(lines: list[str], fns: tuple = ()) -> list[tuple[int, int, str]]:
    """(start, end, name) line spans of `action` bodies, plus the bodies of the named `fn`s,
    by brace depth."""
    spans = []
    i = 0
    while i < len(lines):
        m = re.match(r"\s*(?:action|fn) (\w+)\(", lines[i])
        is_action = m and lines[i].lstrip().startswith("action")
        if m and ((is_action and m.group(1) not in ("init", "next")) or (not is_action and m.group(1) in fns)):
            depth, j = 0, i
            while True:
                depth += lines[j].count("{") - lines[j].count("}")
                if depth <= 0 and j > i:
                    break
                j += 1
            spans.append((i, j, m.group(1)))
            i = j
        i += 1
    return spans


def model_mutants(cfg: dict, testbed: Path) -> list[dict]:
    rel = cfg["spec"]
    text = (testbed / rel).read_text()
    lines = text.splitlines(True)
    found = []
    fns = tuple(cfg.get("model_fns", ()))
    for start, end, action in _action_spans(lines, fns):
        for n in range(start + 1, end):
            line = lines[n]
            code = line.split("//")[0]
            if action in fns:
                # Helper bodies (where a spec keeps its handler logic): swap comparisons only.
                for a, b in REL:
                    k = code.find(a)
                    while k >= 0:
                        new = line[:k] + b + line[k + len(a):]
                        found.append((n, f"replace{a}with{b}in `{code.strip()}` in {action}", new))
                        k = code.find(a, k + 1)
                continue
            if code.strip().startswith("require") and code.rstrip().endswith(";"):
                found.append((n, f"delete `{code.strip()}` in {action}", None))
                for a, b in REL:
                    k = code.find(a)
                    while k >= 0:
                        new = line[:k] + b + line[k + len(a):]
                        found.append((n, f"replace{a}with{b}in `{code.strip()}` in {action}", new))
                        k = code.find(a, k + 1)
            m = re.match(r"\s*(\w+): self\.\1\.update\(", code)
            if m:
                found.append((n, f"drop the write of {m.group(1)} in {action}", None))
    out = []
    for i, (n, name, new) in enumerate(found):
        after = lines[:n] + ([new] if new is not None else []) + lines[n + 1:]
        out.append({
            "id": f"{cfg['name']}-model-{i:03d}", "kind": "model", "file": rel,
            "name": f"{rel}:{n + 1}: {name}", "diff": unified_diff(rel, text, "".join(after)),
        })
    return out


def freeze(cfg: dict, testbed: Path, dest: Path) -> dict:
    sets = {
        "target": cfg["name"],
        "testbed_commit": cfg["testbed_commit"],
        "tools": {"driver": "cargo-mutants 27.1.0 --list --diff --json", "model": "harness/mutants.py"},
        "mutants": impl_mutants(cfg, testbed) + (
            driver_mutants(cfg, testbed) + model_mutants(cfg, testbed)
            if "triage" in cfg.get("tasks", ["triage"]) else []),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(sets, indent=1) + "\n")
    return sets
