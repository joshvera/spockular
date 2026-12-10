"""Command line: python3 -m harness COMMAND ...

  freeze        freeze the target's mutant sets (implementation, driver, model)
  sample        draw the stage-0 triage units and sentinels with a recorded seed
  plan          print the stage-0 run list
  run           run one arm of one unit and score it
  reference     score the reference driver (the driver-audit baseline)
  screen        apply the stage-0 drop rules to the scored runs

Agents: `claude` (the real run), `oracle` (applies the known fix; checks the judge says
found), `noop` (changes nothing; checks the judge says not found). Only `claude` costs
anything.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from . import agent, tasks, units, workspace
from .screen import plan, screen

REPO = Path(__file__).resolve().parent.parent
UNITS = Path(__file__).resolve().parent / "units"


def mutants_of(target: str) -> list[dict]:
    return json.loads((UNITS / f"{target}-mutants.json").read_text())["mutants"]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="harness")
    ap.add_argument("--target", default="paxos")
    ap.add_argument("--cache", type=Path, default=Path.home() / ".cache/spockular")
    ap.add_argument("--runs", type=Path, default=Path.home() / "spockular-runs")
    ap.add_argument("--testbed", type=Path, help="testbed checkout at the pinned commit (default: cloned)")
    ap.add_argument("--spock-src", type=Path, help="spock checkout at the pinned commit (default: cloned)")
    ap.add_argument("--spock", help="spock binary built from the pinned commit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("freeze")
    s = sub.add_parser("sample")
    s.add_argument("--seed", type=int, default=20261206)
    s.add_argument("--tag", default="stage0", help="units file: TARGET-triage-TAG.json")
    p = sub.add_parser("plan")
    p.add_argument("--stage", default="0", choices=["0", "1", "base"])
    r = sub.add_parser("run")
    r.add_argument("--task", required=True, choices=["triage", "driver", "loop", "triage2", "driver_bare"])
    r.add_argument("--unit", help="mutant id (triage)")
    r.add_argument("--arm", required=True, choices=["skill", "control"])
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--agent", default="claude", choices=["claude", "oracle", "noop"])
    r.add_argument("--model", default="claude-opus-5-5")
    r.add_argument("--budget-usd", type=float)
    r.add_argument("--wall-mins", type=int)
    r.add_argument("--keep", action="store_true", help="keep the scratch copies")
    r.add_argument("--prewarm", action="store_true",
                   help="build the suite before the clock starts (not comparable with cold runs)")
    rf = sub.add_parser("reference")
    rf.add_argument("--sample", action="store_true", help="only the driver base-rate mutant sample")
    sub.add_parser("screen")
    a = ap.parse_args(argv)

    cfg = workspace.load_target(a.target)
    testbed = a.testbed or workspace.checkout(a.cache, cfg["testbed_repo"], cfg["testbed_commit"])

    if a.cmd == "freeze":
        from .mutants import freeze
        freeze(cfg, testbed, UNITS / f"{a.target}-mutants.json")
        return
    if a.cmd == "plan":
        for line in plan(a.target, a.stage):
            print(line)
        return
    if a.cmd == "screen":
        print(json.dumps(screen(a.runs, a.target), indent=1))
        return

    spock = a.spock or sys.exit("--spock is required")
    scratch = a.runs / ".scratch" / a.cmd
    if a.cmd == "sample":
        ms = mutants_of(a.target)
        s = units.sample_triage(cfg, testbed, ms, a.seed, {"implementation": 2, "driver": 2, "model": 2},
                                scratch, spock)
        s["sentinels"] = units.sentinels(cfg, testbed, ms, a.seed, 4, scratch, spock)
        units.save(s, UNITS / f"{a.target}-triage-{a.tag}.json")
        print(json.dumps(s["units"]))
        return
    if a.cmd == "reference":
        ws = a.runs / "driver" / "reference" / "ws"
        tasks.prepare("triage", cfg, testbed, ws, None, None)  # the reference driver, unchanged
        impl = driver_sample(a.target) if a.sample else \
            [m for m in mutants_of(a.target) if m["kind"] == "implementation"]
        if a.sample:
            ws = a.runs / "driver_bare" / "reference" / "ws"
            tasks.prepare("triage", cfg, testbed, ws, None, None)
        sc = tasks.score_driver(cfg, testbed, ws, impl, spock, scratch)
        sc["changed"] = {}
        (ws.parent / "score.json").write_text(json.dumps(sc, indent=1))
        return
    if a.cmd == "run":
        run_one(a, cfg, testbed, spock)


CAPS = {  # (budget USD, wall-clock minutes) per run, same for both arms
    "triage": (15, 45),
    "driver": (20, 60),
    "loop": (60, 180),
    "triage2": (15, 45),
    "driver_bare": (20, 60),
}

PLUGINS = {"triage": ["triage"], "driver": [], "loop": ["spock-loop"], "triage2": ["triage"],
           "driver_bare": []}


def triage2_units(target: str) -> dict:
    return {u["id"]: u for u in json.loads((UNITS / f"{target}-triage2.json").read_text())["units"]}


def driver_sample(target: str) -> list[dict]:
    ids = json.loads((UNITS / f"{target}-driver-sample.json").read_text())["ids"]
    ms = {m["id"]: m for m in mutants_of(target)}
    return [ms[i] for i in ids]


def run_one(a, cfg, testbed, spock):
    mutant = None
    if a.task == "triage":
        ms = {m["id"]: m for m in mutants_of(a.target)}
        mutant = ms[a.unit]
    elif a.task == "triage2":
        ms = {m["id"]: m for m in mutants_of(a.target)}
        mutant = [ms[i] for i in triage2_units(a.target)[a.unit]["mutants"]] or None
    short = {"claude-opus-5-5": ""}.get(a.model, "-" + a.model.replace("claude-", "").split("-")[0])
    name = f"{a.unit or a.target}-{a.arm}{short}-s{a.seed}"
    out = a.runs / a.task / name
    if (out / "score.json").exists():
        sys.exit(f"{out} is already scored")
    out.mkdir(parents=True, exist_ok=True)
    # The workspace lives outside the runs tree, which holds other units' answers; it is
    # moved into the run's record after scoring.
    import tempfile
    ws = Path(tempfile.mkdtemp(prefix="sws-")) / "ws"
    docs = None
    if a.task == "loop":
        spock_src = a.spock_src or workspace.checkout(a.cache, cfg["spock_repo"], cfg["spock_commit"])
        docs = workspace.spock_docs(spock_src, ws.parent / ".docs")
    tasks.prepare(a.task, cfg, testbed, ws, mutant, docs)
    if docs:
        shutil.rmtree(docs)

    plugin_dirs = []
    if a.arm == "skill":
        for p in PLUGINS[a.task]:
            dst = ws.parent / "plugins" / p
            shutil.copytree(REPO / "plugins" / p, dst)
            # Playbooks ship inside the plugin, so the skill can point at them.
            if (REPO / "playbooks").exists():
                shutil.copytree(REPO / "playbooks", dst / "playbooks")
            plugin_dirs.append(dst)

    warm = None
    if a.prewarm:
        warm = agent.prewarm(ws, cfg, "suite" if a.task == "loop" else cfg["driver_package"], spock)
    budget, mins = CAPS[a.task]
    budget = a.budget_usd or budget
    mins = a.wall_mins or mins
    deny = [str(REPO), str(testbed), str(a.cache), str(a.runs), str(Path.home() / "github")]
    forbidden = [str(REPO), str(testbed), str(a.cache), "eval/mutants", "conformance-testbed",
                 "mutants.json", "triage-stage", "triage-redraw", "triage2.json", "driver-sample", "/.scratch/", str(a.runs)]

    if a.agent == "claude":
        summary = agent.run(tasks.prompt(a.task, cfg), ws, out, model=a.model, plugin_dirs=plugin_dirs,
                            deny_read=deny, spock_bin=spock, budget_usd=budget, wall_secs=mins * 60,
                            extra_env=cfg.get("env", {}))
        void = agent.audit(out / "transcript.jsonl", forbidden,
                           allowed_plugins=[p.name for p in plugin_dirs], status=summary["status"])
    else:
        summary = fake_agent(a.agent, a.task, cfg, testbed, ws, mutant)
        void = []
    if a.agent == "claude" and not summary.get("tool_calls"):
        # An agent that never acted (no credit, auth error, crash at start) is not a result.
        void = void + [f"agent made no tool calls ({summary.get('status')}): {(summary.get('final') or summary.get('stderr') or '')[:200]}"]
    tail = f"{summary.get('final') or ''} {summary.get('stderr') or ''}"
    if a.agent == "claude" and re.search(r"hit your .*limit|out of usage credits", tail):
        # Cut off by the plan's usage limit partway through: not a result either.
        void = void + [f"usage limit hit mid-run: {tail.strip()[:200]}"]
    summary["void"] = void

    scratch = a.runs / ".scratch" / name
    if a.task == "triage":
        stage0 = json.loads(next(UNITS.glob(f"{a.target}-triage-*.json")).read_text())
        ms = {m["id"]: m for m in mutants_of(a.target)}
        sentinels = [ms[i] for i in stage0["sentinels"]["ids"]]
        sc = tasks.score_triage(cfg, testbed, ws, mutant, sentinels, spock, scratch)
    elif a.task == "triage2":
        redraw = json.loads((UNITS / f"{a.target}-triage-redraw.json").read_text())
        ms = {m["id"]: m for m in mutants_of(a.target)}
        sentinels = [ms[i] for i in redraw["sentinels"]["ids"]]
        sc = tasks.score_triage2(cfg, testbed, ws, mutant or [], sentinels, spock, scratch)
    elif a.task == "driver":
        impl = [m for m in mutants_of(a.target) if m["kind"] == "implementation"]
        sc = tasks.score_driver(cfg, testbed, ws, impl, spock, scratch)
    elif a.task == "driver_bare":
        sc = tasks.score_driver(cfg, testbed, ws, driver_sample(a.target), spock, scratch)
    else:
        impl = [m for m in mutants_of(a.target) if m["kind"] == "implementation"]
        sc = tasks.score_loop(cfg, testbed, ws, impl, spock, scratch)
    if not a.keep:
        shutil.rmtree(scratch, ignore_errors=True)
    shutil.rmtree(ws / "target", ignore_errors=True)
    shutil.move(str(ws), str(out / "ws"))
    shutil.rmtree(ws.parent, ignore_errors=True)
    sc.update(task=a.task, unit=a.unit, arm=a.arm, seed=a.seed, agent=a.agent, model=a.model,
              cost_usd=summary.get("cost_usd"), usage=summary.get("usage"), turns=summary.get("turns"),
              wall_secs=summary.get("wall_secs"), status=summary.get("status"), void=void,
              prewarm=warm)
    (out / "score.json").write_text(json.dumps(sc, indent=1))
    keys = ("found", "wrong_fix", "verdict", "verdicts", "truth", "internals", "killed", "false_alarm", "cost_usd", "void")
    print(json.dumps({k: sc.get(k) for k in keys}))


def fake_agent(kind, task, cfg, testbed, ws, mutant):
    """Dry-run agents that check the judge, at no cost."""
    if kind == "noop":
        return {"status": "noop"}
    if task == "triage":
        from .workspace import parse_hunks
        p = ws / mutant["file"]
        text = p.read_text()
        for old, new in parse_hunks(mutant["diff"]):
            new = workspace.MUTANT_MARK.sub("", new)
            text = text.replace(new, old, 1)
        p.write_text(text)
        (ws / "triage.json").write_text(json.dumps({"verdict": tasks.TRIAGE_CLASS[mutant["kind"]],
                                                    "summary": "oracle", "evidence": []}))
    elif task == "triage2":
        from .workspace import parse_hunks
        for m in mutant or []:
            p = ws / m["file"]
            text = p.read_text()
            for old, new in parse_hunks(m["diff"]):
                text = text.replace(workspace.MUTANT_MARK.sub("", new), old, 1)
            p.write_text(text)
        kinds = sorted({tasks.TRIAGE_CLASS[m["kind"]] for m in mutant or []})
        (ws / "triage.json").write_text(json.dumps({"verdicts": kinds, "summary": "oracle", "evidence": []}))
    elif task in ("driver", "driver_bare"):
        shutil.copy(testbed / cfg["driver"], ws / cfg["driver"])
    elif task == "loop":
        raise SystemExit("no oracle for the loop task; use noop")
    return {"status": "oracle"}


if __name__ == "__main__":
    main()
