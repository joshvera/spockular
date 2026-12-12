"""Blinded workspaces for agent runs.

Every run starts from a fresh copy of the testbed at a pinned commit, cut down to the
files the task needs. Nothing that names a mutant goes in: no eval/ data, no xtask, no
golden pins, no git history. The copy gets its own one-commit git repo, so the judge can
diff what the agent changed and the agent's `git log` shows nothing useful.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_target(name: str) -> dict:
    return json.loads((HERE / "targets" / f"{name}.json").read_text())


def sh(cmd: list[str], cwd: Path | None = None, **kw) -> subprocess.CompletedProcess:
    """Run cmd; on failure raise with its stderr. GIT_* variables from the calling shell
    (a hook or an agent session can set GIT_DIR or GIT_INDEX_FILE) are dropped, so git
    always works on the workspace's own repo."""
    import os

    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    res = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, env=env, **kw)
    if res.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} in {cwd}: exit {res.returncode}: {res.stderr.strip()[-2000:]}")
    return res


def checkout(cache: Path, repo: str, commit: str) -> Path:
    """A clean tree of `repo` at `commit`, cached under `cache`."""
    dest = cache / f"{Path(repo).name}-{commit[:12]}"
    if (dest / ".done").exists():
        return dest
    if dest.exists():
        shutil.rmtree(dest)
    cache.mkdir(parents=True, exist_ok=True)
    sh(["git", "clone", "--quiet", "--filter=blob:none", repo, str(dest)])
    sh(["git", "checkout", "--quiet", commit], cwd=dest)
    (dest / ".done").write_text(commit)
    return dest


# ---- diffs -------------------------------------------------------------------------

def parse_hunks(diff: str) -> list[tuple[str, str]]:
    """(old block, new block) per hunk of a unified diff, matched by content later."""
    hunks: list[tuple[list[str], list[str]]] = []
    cur = None
    for line in diff.splitlines():
        if line.startswith("@@"):
            cur = ([], [])
            hunks.append(cur)
        elif cur is None or line.startswith(("---", "+++")):
            continue
        elif line.startswith("-"):
            cur[0].append(line[1:])
        elif line.startswith("+"):
            cur[1].append(line[1:])
        elif line.startswith(" ") or line == "":
            cur[0].append(line[1:])
            cur[1].append(line[1:])
        elif line.startswith("\\"):
            continue
    return [("\n".join(o) + "\n", "\n".join(n) + "\n") for o, n in hunks]


MUTANT_MARK = re.compile(r"\s*/\* ~ changed by cargo-mutants ~ \*/")


def apply_diff(path: Path, diff: str) -> None:
    """Apply `diff` to `path` by matching each hunk's old text exactly once.

    cargo-mutants marks each change with a comment; it is stripped so the agent can't grep
    for it.
    """
    text = path.read_text()
    for old, new in parse_hunks(diff):
        new = MUTANT_MARK.sub("", new)
        count = text.count(old)
        if count != 1:
            raise ValueError(f"{path}: hunk matches {count} times")
        text = text.replace(old, new)
    path.write_text(text)


def unified_diff(path_label: str, before: str, after: str) -> str:
    import difflib

    return "".join(
        difflib.unified_diff(
            before.splitlines(True), after.splitlines(True), f"a/{path_label}", f"b/{path_label}", n=8
        )
    )


# ---- export --------------------------------------------------------------------------

WORKSPACE_TOML = """[workspace]
resolver = "3"
members = [{members}]

[workspace.package]
edition = "2024"
version = "0.1.0"
license = "MIT"

[workspace.dependencies]
serde = {{ version = "1", features = ["derive"] }}
serde_json = "1"
consensus = {{ path = "crates/consensus" }}
harness = {{ path = "crates/harness" }}
"""

DRIVER_STUB = '''//! The driver for `{impl}` against `{spec}`'s `{model}`.
//! Write it here: `tests/replay.rs` expects a `{dtype}` type that implements
//! `generated::Driver`.

#[rustfmt::skip]
pub mod generated;
'''

SUITE_TOML = """[package]
name = "suite"
edition.workspace = true
version.workspace = true
license.workspace = true

[dependencies]
consensus.workspace = true
harness.workspace = true
serde.workspace = true
serde_json.workspace = true
"""


def _copy(src: Path, dst: Path) -> None:
    if src.is_dir():
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("target", ".git"), copy_function=shutil.copy)
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dst)


def _drop_test(path: Path, name: str) -> None:
    """Remove `fn name` (with its doc comment and attributes) from a Rust test file."""
    text = path.read_text()
    pat = re.compile(
        r"((?:^///[^\n]*\n)*(?:^#\[[^\n]*\]\n)*^fn " + re.escape(name) + r"\(\)[^\n]*\{\n.*?^\}\n)",
        re.M | re.S,
    )
    new, n = pat.subn("", text)
    if n != 1:
        raise ValueError(f"{path}: test {name} found {n} times")
    path.write_text(new)


def _consensus_only(ws: Path, module: str) -> None:
    """Keep only `module` in the consensus crate, so other targets don't leak in."""
    src = ws / "crates/consensus/src"
    for f in src.iterdir():
        if f.name not in ("lib.rs", f"{module}.rs"):
            f.unlink()
    lib = (src / "lib.rs").read_text()
    head = [l for l in lib.splitlines() if l.startswith("//!")]
    (src / "lib.rs").write_text("\n".join(head + ["", f"pub mod {module};", ""]))


def _git_init(ws: Path) -> None:
    sh(["git", "init", "--quiet", "-b", "main"], cwd=ws)
    sh(["git", "config", "commit.gpgsign", "false"], cwd=ws)
    sh(["git", "add", "-A"], cwd=ws)
    sh(
        ["git", "-c", "user.name=workspace", "-c", "user.email=workspace@localhost",
         "commit", "--quiet", "-m", "workspace"],
        cwd=ws,
    )


def export(kind: str, cfg: dict, testbed: Path, ws: Path, mutation: dict | None = None,
           description: Path | None = None) -> Path:
    """Write a blinded workspace for task `kind` (triage, driver, loop) to `ws`.

    `mutation` is {"file": ..., "diff": ...} applied before anything else is scrubbed.
    """
    if ws.exists():
        shutil.rmtree(ws)
    ws.mkdir(parents=True)
    members = ["crates/harness"]
    if cfg.get("consensus", True):
        _copy(testbed / "crates/consensus", ws / "crates/consensus")
        _consensus_only(ws, Path(cfg["impl"]).stem)
        members.insert(0, "crates/consensus")
    _copy(testbed / "crates/harness", ws / "crates/harness")
    _copy(testbed / "Cargo.lock", ws / "Cargo.lock")
    for rel in cfg.get("copy", []):
        _copy(testbed / rel, ws / rel)
    members += cfg.get("members_extra", [])

    if kind in ("triage", "driver"):
        _copy(testbed / cfg["spec_dir"], ws / cfg["spec_dir"])
        drv = ws / cfg["driver_crate"]
        _copy(testbed / cfg["driver_crate"] / "Cargo.toml", drv / "Cargo.toml")
        _copy(testbed / cfg["driver_crate"] / "src", drv / "src")
        _copy(testbed / cfg["driver_crate"] / "tests/replay.rs", drv / "tests/replay.rs")
        (drv / "pins").mkdir()
        (drv / "pins/README.md").write_text("Pinned cases of real bugs found in the implementation.\n")
        for t in cfg.get("drop_tests", []):
            _drop_test(drv / "tests/replay.rs", t)
        members.append(cfg["driver_crate"])
        if kind == "driver":
            (ws / cfg["driver"]).write_text(DRIVER_STUB.format(
                impl=cfg.get("driver_impl_name", "consensus::paxos"),
                spec=cfg.get("spec", "specs/paxos/paxos.spock"),
                model=cfg.get("model", "three_acceptors"), dtype=cfg.get("driver_type", "Paxos")))
    elif kind == "loop":
        (ws / "crates/suite/src").mkdir(parents=True)
        (ws / "crates/suite/Cargo.toml").write_text(SUITE_TOML)
        (ws / "crates/suite/src/lib.rs").write_text("")
        (ws / "specs").mkdir()
        members.append("crates/suite")
        if description:
            _copy(description, ws / "DESCRIPTION.md")
    else:
        raise ValueError(kind)

    # One mutant, or a list of them (a multi-defect unit), applied in order.
    for m in ([] if mutation is None else mutation if isinstance(mutation, list) else [mutation]):
        apply_diff(ws / m["file"], m["diff"])
    for rel, pairs in cfg.get("scrub", {}).items():
        p = ws / rel
        text = p.read_text()
        for old, new in pairs:
            text = text.replace(old, new)
        p.write_text(text)

    member_list = ", ".join(f'"{m}"' for m in members)
    if cfg.get("workspace_toml") == "copy":
        # The testbed's own root manifest (its workspace dependencies), cut to these members.
        root = (testbed / "Cargo.toml").read_text()
        root, n = re.subn(r"^members = \[.*?\]", f"members = [{member_list}]", root, count=1, flags=re.M | re.S)
        assert n == 1, "no members line in the testbed's Cargo.toml"
        (ws / "Cargo.toml").write_text(root)
    else:
        (ws / "Cargo.toml").write_text(WORKSPACE_TOML.format(members=member_list))
    (ws / ".gitignore").write_text("target/\n.tools/\n")
    # The lock file is the full testbed's; let cargo prune it to this workspace now, so a
    # build during the run doesn't show up as an edit outside the agent's files.
    # Fetch dependencies now, outside the agent's sandbox, which has no network.
    subprocess.run(["cargo", "fetch"], cwd=ws, capture_output=True, text=True)
    subprocess.run(["cargo", "metadata", "--offline", "--format-version", "1"], cwd=ws,
                   capture_output=True, text=True)
    _git_init(ws)
    return ws


def spock_docs(spock: Path, dest: Path) -> Path:
    """Spock's own docs (README, exit codes, RFDs, design notes), no example specs."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    _copy(spock / "README.md", dest / "README.md")
    for sub in ("exit-codes.md", "rfds", "design"):
        if (spock / "docs" / sub).exists():
            _copy(spock / "docs" / sub, dest / sub)
    return dest
