"""Run one agent arm with headless Claude Code (`claude -p`).

Both arms get the same model, prompt, tools, caps and sandbox. The only difference is
`--plugin-dir` with the skill under test in the skill arm.

Isolation, checked rather than trusted:

- Settings come only from the run's own --settings file (`--setting-sources ""` keeps user
  and project settings out) and MCP servers are off (`--strict-mcp-config`).
- Shell commands run in Claude Code's sandbox with no network and no reads of the paths in
  `deny_read` (the testbed checkouts and this repo, which hold the mutant lists). The Read
  tool gets matching deny rules. WebFetch and WebSearch are disallowed.
- After the run, `audit` scans every tool call in the transcript for those paths and for
  skills or plugins the arm should not have. A run that trips it is void, not scored.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path


def settings(ws: Path, deny_read: list[str]) -> dict:
    return {
        "permissions": {
            "defaultMode": "acceptEdits",
            "deny": [f"Read(/{p.rstrip('/')}/**)" if p.startswith("/") else f"Read({p}/**)"
                     for p in deny_read] + ["WebFetch", "WebSearch"],
        },
        "sandbox": {
            "enabled": True,
            "autoAllowBashIfSandboxed": True,
            "allowUnsandboxedCommands": False,
            "filesystem": {"denyRead": deny_read},
            "network": {"allowedDomains": []},
        },
        "includeCoAuthoredBy": False,
        "cleanupPeriodDays": 30,
    }


def install_tools(ws: Path, spock_bin: str) -> Path:
    """Put the pinned spock in the workspace's `.tools`, which the agent has on PATH."""
    bindir = ws / ".tools"
    bindir.mkdir(exist_ok=True)
    shutil.copy2(spock_bin, bindir / "spock")
    return bindir


def agent_env(ws: Path, extra_env: dict | None = None) -> dict[str, str]:
    """The environment the agent (and anything it runs, cargo included) sees."""
    bindir = ws / ".tools"
    env = dict(os.environ)
    env["PATH"] = f"{bindir}:{env['PATH']}"
    env["SPOCK_BIN"] = str(bindir / "spock")
    env["CARGO_NET_OFFLINE"] = "true"
    # The target's own environment (raft-rs: SPOCK_VM=1), as the judge's suite runs get it.
    # Before 2026-12-10 agents ran without it, so raft-rs suites took 2-5x longer for them.
    env.update(extra_env or {})
    for k in list(env):
        if k.startswith(("CLAUDE_CODE_", "CLAUDECODE")) and k not in ("CLAUDE_CODE_OAUTH_TOKEN",):
            env.pop(k)
    return env


def prewarm(ws: Path, cfg: dict, package: str, spock_bin: str) -> dict:
    """Build `package`'s tests in `ws` with the agent's own environment and profile, before
    the clock starts, so the agent pays only for rebuilding what it edits. A failed build
    (the driver task's stub doesn't compile) still leaves every dependency built."""
    install_tools(ws, spock_bin)
    profile = ["--release"] if cfg.get("release") else []
    t0 = time.time()
    res = subprocess.run(["cargo", "test", *profile, "--no-run", "-q", "-p", package], cwd=ws,
                         env=agent_env(ws, cfg.get("env")), capture_output=True, text=True)
    return {"status": "built" if res.returncode == 0 else "failed", "secs": round(time.time() - t0, 1)}


def run(prompt: str, ws: Path, out: Path, *, model: str, plugin_dirs: list[Path], deny_read: list[str],
        spock_bin: str, budget_usd: float, wall_secs: int, extra_dirs: list[Path] = (),
        extra_env: dict | None = None) -> dict:
    """Run the agent in `ws`; write the stream-json transcript and a summary under `out`."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "settings.json").write_text(json.dumps(settings(ws, deny_read), indent=1))
    install_tools(ws, spock_bin)
    cmd = [
        "claude", "-p", prompt,
        "--model", model,
        "--output-format", "stream-json", "--verbose",
        "--setting-sources", "",
        "--settings", str(out / "settings.json"),
        "--strict-mcp-config",
        "--disallowed-tools", "WebFetch", "WebSearch",
        "--max-budget-usd", str(budget_usd),
        "--no-session-persistence",
    ]
    for d in plugin_dirs:
        cmd += ["--plugin-dir", str(d)]
    for d in extra_dirs:
        cmd += ["--add-dir", str(d)]
    env = agent_env(ws, extra_env)
    t0 = time.time()
    with open(out / "transcript.jsonl", "w") as f:
        try:
            proc = subprocess.run(cmd, cwd=ws, env=env, stdout=f, stderr=subprocess.PIPE, text=True,
                                  timeout=wall_secs)
            status = "done" if proc.returncode == 0 else f"exit {proc.returncode}"
            err = proc.stderr[-4000:]
        except subprocess.TimeoutExpired:
            status, err = "wall_clock_cap", ""
    if "Sandbox disabled" in err:
        status = "sandbox_disabled"  # fail closed: audit() voids the run
    summary = summarize(out / "transcript.jsonl")
    summary.update(status=status, wall_secs=round(time.time() - t0, 1), stderr=err, cmd=cmd[:1] + cmd[3:])
    (out / "agent.json").write_text(json.dumps(summary, indent=1))
    return summary


def events(path: Path):
    for line in path.read_text().splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def summarize(path: Path) -> dict:
    s = {"cost_usd": None, "usage": None, "turns": None, "skills": None, "plugins": None,
         "tool_calls": 0}
    for e in events(path):
        if e.get("type") == "system" and e.get("subtype") == "init":
            s["skills"] = e.get("skills")
            s["plugins"] = e.get("plugins")
            s["model"] = e.get("model")
        elif e.get("type") == "assistant":
            for c in e.get("message", {}).get("content", []):
                if c.get("type") == "tool_use":
                    s["tool_calls"] += 1
        elif e.get("type") == "result":
            s["cost_usd"] = e.get("total_cost_usd")
            s["usage"] = e.get("usage")
            s["turns"] = e.get("num_turns")
            s["result_subtype"] = e.get("subtype")
            s["final"] = (e.get("result") or "")[-2000:]
    return s


def audit(path: Path, forbidden: list[str], allowed_plugins: list[str], status: str = "") -> list[str]:
    """Reasons to void the run: the sandbox was off, a tool call names a forbidden path, or a
    plugin the arm should not have was loaded."""
    problems = ["sandbox disabled"] if status == "sandbox_disabled" else []
    for e in events(path):
        if e.get("type") == "system" and e.get("subtype") == "init":
            for p in e.get("plugins") or []:
                if isinstance(p, dict) and p.get("path") == "builtin":
                    continue  # Claude Code's own, the same in both arms
                name = p.get("name") if isinstance(p, dict) else str(p)
                if name not in allowed_plugins:
                    problems.append(f"unexpected plugin {name}")
        if e.get("type") != "assistant":
            continue
        for c in e.get("message", {}).get("content", []):
            if c.get("type") != "tool_use":
                continue
            blob = json.dumps(c.get("input", {}))
            for f in forbidden:
                if f and f in blob:
                    problems.append(f"{c.get('name')} names {f}")
    return sorted(set(problems))
