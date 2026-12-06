#!/usr/bin/env python3
"""Recreate the run directories and prompts for one batch.

usage: setup_runs.py SYSTEM SEED OUT [--per-arm N] [--prefix P] [--template FILE]
  SYSTEM  1 (Raft, harness/) or 2 (inbox, harness2/)
  SEED    shuffle seed (system 1 used 20261206, system 2 used 20261207)
  OUT     directory to create run folders and prompt-<run>.txt files in
  --prefix   run-id prefix (default r for system 1, s for system 2; the Sonnet batch used t)
  --template prompt template (default harness/prompt-template.txt; the Opus system-1 batch
             used harness/prompt-template-v1.txt, which lacks the "not even /tmp" rule)

Each run folder gets the agent-visible files (SYSTEM.md, impl/, check, begin-phase-b),
the hidden .tools/ (check wrapper, phase-B diff and source, language) and an empty .log/.
TLC and spock paths are set in check.py (TLC_JAR, SPOCK_BIN); edit them for your machine.
The Spock arm's REF directory is built by harness/build_spock_ref.sh; pass its path in
SPOCK_REF.
"""
import json, os, random, shutil, sys

here = os.path.dirname(os.path.abspath(__file__))
system, seed, out = sys.argv[1], int(sys.argv[2]), os.path.abspath(sys.argv[3])
per_arm = int(sys.argv[sys.argv.index("--per-arm") + 1]) if "--per-arm" in sys.argv else 3
src = here if system == "1" else os.path.join(os.path.dirname(here), "harness2")
name = {"1": ("Raft", "raft"), "2": ("Inbox", "inbox")}[system]
def opt(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default
prefix = opt("--prefix", {"1": "r", "2": "s"}[system])
template_path = opt("--template", os.path.join(here, "prompt-template.txt"))
ref = os.environ.get("SPOCK_REF")
if not ref:
    sys.exit("set SPOCK_REF to the directory harness/build_spock_ref.sh made")

arms = ["tla"] * per_arm + ["spock"] * per_arm
random.seed(seed)
random.shuffle(arms)

lang_text = {
    "tla": (f"TLA+, checked with TLC. Put the spec in WS/spec/{name[0]}.tla and the TLC config in "
            f"WS/spec/{name[0]}.cfg. `./check` runs `tlc2.TLC -workers 1 -config {name[0]}.cfg "
            f"[your extra args] {name[0]}.tla` in WS/spec.",
            f"WS/spec/{name[0]}.tla and WS/spec/{name[0]}.cfg", ""),
    "spock": ("Spock, a model-checking language (TLA's logic of actions with Rust-like syntax). "
              f"You have probably never seen it. Read-only reference in REF = {ref}: REF/SKILL.md "
              "(how to write and check specs), REF/RFD0001-spock-language.md (the language), "
              "REF/specs/ (130 example specs). `./check` runs `spock check --workers 1 "
              f"{name[1]}.spock [your extra args]` in WS/spec; pass `--model NAME` if the file has "
              "more than one model.",
              f"WS/spec/{name[1]}.spock", " and the reference directory REF named below"),
}
template = open(template_path).read()
os.makedirs(out, exist_ok=True)
order = []
for i, lang in enumerate(arms, 1):
    run = f"{prefix}{i}"
    ws = os.path.join(out, run)
    os.makedirs(os.path.join(ws, "spec"))
    os.makedirs(os.path.join(ws, ".log"))
    shutil.copy(os.path.join(src, "SYSTEM.md"), ws)
    shutil.copytree(os.path.join(src, "impl"), os.path.join(ws, "impl"))
    for f in ("check", "begin-phase-b"):
        shutil.copy(os.path.join(here, f), ws)
    shutil.copytree(os.path.join(src, "tools"), os.path.join(ws, ".tools"))
    open(os.path.join(ws, ".tools", "lang"), "w").write(lang)
    open(os.path.join(ws, ".log", "phase"), "w").write("A\n")
    text, files, refnote = lang_text[lang]
    prompt = (template.replace("{WS}", ws).replace("{LANG}", text)
              .replace("{FILES}", files).replace("{REFNOTE}", refnote))
    open(os.path.join(out, f"prompt-{run}.txt"), "w").write(prompt)
    order.append({"run": run, "lang": lang})
json.dump(order, open(os.path.join(out, "order.json"), "w"), indent=1)
print(json.dumps(order))
