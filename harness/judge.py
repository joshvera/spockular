"""Mechanical verdicts. The agent's own claims never count: Spock replay (through the
testbed's reference suite or the agent's suite) and the files on disk decide.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path

from .workspace import apply_diff, sh

TEST_FAIL = re.compile(r"^    (\S+)$", re.M)


def run_suite(ws: Path, package: str, spock_bin: str, timeout: int = 900,
              target_dir: Path | None = None, cfg: dict | None = None) -> dict:
    """`cargo test -p package` in `ws`. pass / fail / compile_error / timeout. The target's
    config may ask for a release build and extra environment (raft-rs: SPOCK_VM=1)."""
    cfg = cfg or {}
    env = dict(os.environ, SPOCK_BIN=spock_bin, CARGO_TERM_COLOR="never", **cfg.get("env", {}))
    profile = ["--release"] if cfg.get("release") else []
    if target_dir:
        env["CARGO_TARGET_DIR"] = str(target_dir)
    t0 = time.time()
    build = subprocess.run(["cargo", "test", *profile, "--no-run", "-q", "-p", package], cwd=ws, env=env,
                           capture_output=True, text=True)
    if build.returncode != 0:
        return {"status": "compile_error", "secs": round(time.time() - t0, 1),
                "log": build.stderr[-4000:]}
    # Own process group, so a timeout kills the test binary too, not only cargo (an
    # orphaned mutant binary can spin for hours after its run is scored).
    proc = subprocess.Popen(["cargo", "test", *profile, "-q", "-p", package], cwd=ws, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        return {"status": "timeout", "secs": round(time.time() - t0, 1)}
    res = subprocess.CompletedProcess(proc.args, proc.returncode, stdout, stderr)
    out = res.stdout + res.stderr
    failed = []
    if "failures:" in out:
        tail = out.split("failures:")[-1]
        failed = TEST_FAIL.findall(tail)
    return {
        "status": "pass" if res.returncode == 0 else "fail",
        "secs": round(time.time() - t0, 1),
        "failed": failed,
        "log": "" if res.returncode == 0 else out[-4000:],
    }


def changed_files(ws: Path) -> dict[str, str]:
    """Files the agent changed since the workspace commit: path -> added/modified/deleted."""
    sh(["git", "add", "-A"], cwd=ws)
    res = sh(["git", "diff", "--cached", "--name-status", "HEAD", "--"], cwd=ws)
    out = {}
    for line in res.stdout.splitlines():
        status, *paths = line.split("\t")
        out[paths[-1]] = {"A": "added", "M": "modified", "D": "deleted"}.get(status[0], status)
    return out


def agent_diff(ws: Path) -> str:
    sh(["git", "add", "-A"], cwd=ws)
    return sh(["git", "diff", "--cached", "HEAD", "--"], cwd=ws).stdout


def restore(ws: Path, original: Path, rels: list[str]) -> None:
    """Put `rels` (files or dirs) back as they are in `original`, so the agent can't win by
    editing the tests or the code under test."""
    for rel in rels:
        dst = ws / rel
        if dst.is_dir():
            shutil.rmtree(dst)
        elif dst.exists():
            dst.unlink()
        src = original / rel
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("target", ".git"), copy_function=shutil.copy)
        elif src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)


def kill_table(ws: Path, package: str, mutants: list[dict], spock_bin: str, clean_secs: float,
               scratch: Path, cfg: dict | None = None) -> list[dict]:
    """Run the suite in `ws` once per mutant (applied to a scratch copy). A kill is a failing
    suite; compile errors are unviable; a run over 5x clean + 300 s is a timeout. Neither
    counts (eval/RULE.md's convention)."""
    rows = []
    target = scratch / "target"
    for m in mutants:
        copy = scratch / "ws"
        if copy.exists():
            shutil.rmtree(copy)
        shutil.copytree(ws, copy, ignore=shutil.ignore_patterns("target", ".git"), copy_function=shutil.copy)
        try:
            apply_diff(copy / m["file"], m["diff"])
        except ValueError as e:
            rows.append({"id": m["id"], "status": "unapplied", "why": str(e)})
            continue
        r = run_suite(copy, package, spock_bin, timeout=int(5 * clean_secs + 300), target_dir=target, cfg=cfg)
        rows.append({"id": m["id"], "status": r["status"], "secs": r["secs"],
                     "failed": r.get("failed", [])})
    return rows
