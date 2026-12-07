"""D2b diff hint, offline scoring over eval run 3a (rule: docs/ablation.md and the project
report "Scoring hard-to-test Spockular skills").

For each frozen machine mutant of the 9 pool targets, ground truth is eval 3a's per-witness
outcome. A ranking orders the target's frozen witnesses (goals); its score on a mutant is
the rank of the first killing goal among goals with a recorded outcome, and single-fault
APFD = 1 - r/n + 1/(2n).

Fixed before any agent ranking exists:
- Units: mutants with at least one killing witness. Mutants nothing kills, and mutants
  only walks kill, are excluded and counted.
- Goal universe per mutant: witnesses with a recorded outcome on that mutant. Eval 3a
  stops a group after its first kill, so later witnesses of that group are unknown; they
  are dropped for every ranker alike.
- Baselines: (i) Spock's default order (measure-file order); (ii) name match: goals whose
  action's driver method reaches the mutated function (by name, transitively through the
  implementation file) first, each block in default order.

Usage: python3 -I score.py EVAL_DIR TESTBED [RANKINGS.jsonl]
"""

import json
import re
import statistics
import sys
from math import comb
from pathlib import Path

TARGETS = ["abp", "circbuf", "inbox", "kvs", "memref", "paxos", "ring", "two_phase", "unrelated"]


def action_of(goal: str) -> str:
    return re.split(r"[#!]", goal.split("::")[-1])[0]


def mutated_fn(name: str, impl_src: str) -> str | None:
    """The item the mutant changes: the nearest `fn` or `const` at or above its line."""
    line = int(name.split(":")[1])
    for text in reversed(impl_src.splitlines()[:line]):
        m = re.search(r"\b(?:fn|const|static)\s+(\w+)", text)
        if m:
            return m.group(1)
    return None


def fn_bodies(src: str) -> dict[str, str]:
    out, it = {}, list(re.finditer(r"\bfn (\w+)", src))
    for i, m in enumerate(it):
        end = it[i + 1].start() if i + 1 < len(it) else len(src)
        out.setdefault(m.group(1), "")
        out[m.group(1)] += src[m.start():end]
    return out


def reaches(driver_src: str, impl_src: str, fn: str) -> set[str]:
    """Driver methods whose body mentions fn, or an impl function that (transitively) does."""
    impl = fn_bodies(impl_src)
    callers = {fn}
    changed = True
    while changed:
        changed = False
        for name, body in impl.items():
            if name not in callers and any(re.search(rf"\b{re.escape(c)}\b", body.split("{", 1)[-1]) for c in callers):
                callers.add(name)
                changed = True
    drv = fn_bodies(driver_src)
    hit = set()
    for name, body in drv.items():
        b = body.split("{", 1)[-1]
        if any(re.search(rf"\b{re.escape(c)}\b", b) for c in callers):
            hit.add(name)
    # helper methods in the driver that reach it: propagate to driver methods calling them
    changed = True
    while changed:
        changed = False
        for name, body in drv.items():
            if name not in hit and any(re.search(rf"\b{re.escape(h)}\b", body.split("{", 1)[-1]) for h in hit):
                hit.add(name)
                changed = True
    return hit


def load(eval_dir: Path, testbed: Path):
    units, excluded = [], {"unviable_or_not_run": 0, "no_kill": 0, "walk_only": 0}
    for t in TARGETS:
        order = [json.loads(l)["id"] for l in open(eval_dir / "measure" / f"{t}.jsonl")
                 if json.loads(l).get("kind") == "witness"]
        muts = {m["id"]: m for m in json.loads((eval_dir / "mutants" / f"{t}.json").read_text())["mutants"]}
        impl_file = json.loads((eval_dir / "mutants" / f"{t}.json").read_text())["file"]
        impl_src = (testbed / impl_file).read_text()
        driver_src = (testbed / "crates/drivers" / t / "src/lib.rs").read_text()
        for f in sorted((eval_dir / "runs" / t).glob(f"{t}-[0-9]*.jsonl")):
            recs = [json.loads(l) for l in open(f)]
            outcome = {r["id"]: r["result"]["outcome"] for r in recs if r.get("kind") == "witness"}
            kills = {g for g, o in outcome.items() if o in ("fail", "panic")}  # eval/RULE.md: a panic kills
            mid = f.stem
            if not outcome and not any(r.get("kind") == "walk" for r in recs):
                excluded["unviable_or_not_run"] += 1
                continue
            if not kills:
                walk_kill = any(r.get("kind") == "walk" and r.get("result", {}).get("outcome") in ("fail", "panic") for r in recs)
                excluded["walk_only" if walk_kill else "no_kill"] += 1
                continue
            fn = mutated_fn(muts[mid]["name"], impl_src)
            units.append({"target": t, "id": mid, "fn": fn, "order": [g for g in order if g in outcome],
                          "kills": kills, "reach": reaches(driver_src, impl_src, fn) if fn else set()})
    return units, excluded


def first_kill(ranking: list[str], u) -> int:
    known = [g for g in ranking if g in u["order"]]
    known += [g for g in u["order"] if g not in known]  # goals a ranking left out go last, default order
    return next(i for i, g in enumerate(known, 1) if g in u["kills"])


def apfd(r: int, n: int) -> float:
    return 1 - r / n + 1 / (2 * n)


def name_match(u) -> list[str]:
    hit = [g for g in u["order"] if action_of(g) in u["reach"]]
    return hit + [g for g in u["order"] if g not in hit]


def sign_test(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def compare(units, a, b, label):
    ra = {u["id"]: first_kill(a(u), u) for u in units}
    rb = {u["id"]: first_kill(b(u), u) for u in units}
    wins = sum(ra[k] < rb[k] for k in ra)
    losses = sum(ra[k] > rb[k] for k in ra)
    per_target = {}
    for u in units:
        d = per_target.setdefault(u["target"], [0, 0, 0])
        d[0 if ra[u["id"]] < rb[u["id"]] else 1 if ra[u["id"]] > rb[u["id"]] else 2] += 1
    return {
        "compare": label, "units": len(units), "wins": wins, "losses": losses, "ties": len(units) - wins - losses,
        "sign_p": round(sign_test(wins, losses), 4),
        "median_rank_gain": statistics.median(rb[k] - ra[k] for k in ra),
        "mean_first_kill": [round(statistics.mean(ra.values()), 2), round(statistics.mean(rb.values()), 2)],
        "mean_apfd": [round(statistics.mean(apfd(ra[u["id"]], len(u["order"])) for u in units), 3),
                      round(statistics.mean(apfd(rb[u["id"]], len(u["order"])) for u in units), 3)],
        "first_goal_kills": [sum(r == 1 for r in ra.values()), sum(r == 1 for r in rb.values())],
        "per_target_win_loss_tie": per_target,
    }


def main():
    eval_dir, testbed = Path(sys.argv[1]), Path(sys.argv[2])
    units, excluded = load(eval_dir, testbed)
    default = lambda u: u["order"]
    out = {"excluded": excluded, "no_reach": sum(not u["reach"] for u in units),
           "results": [compare(units, name_match, default, "name_match vs default")]}
    if len(sys.argv) > 3:
        ranks = {r["id"]: r["ranking"] for r in map(json.loads, open(sys.argv[3]))}
        agent = lambda u: ranks.get(u["id"], [])
        out["results"].append(compare(units, agent, name_match, "agent vs name_match"))
        out["results"].append(compare(units, agent, default, "agent vs default"))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
