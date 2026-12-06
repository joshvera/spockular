import json, os, subprocess, sys, time
ws = sys.argv[1]; args = sys.argv[2:]
lang = open(os.path.join(ws, ".tools/lang")).read().strip()
phase = open(os.path.join(ws, ".log/phase")).read().strip()
spec = os.path.join(ws, "spec")
if lang == "tla":
    cmd = ["java", "-XX:+UseParallelGC", "-cp", os.environ.get("TLC_JAR", "/home/claude/tools/tla2tools.jar"), "tlc2.TLC",
           "-workers", "1", "-cleanup", "-metadir", "/tmp/tlc-" + os.path.basename(ws),
           "-config", "Inbox.cfg"] + args + ["Inbox.tla"]
else:
    os.environ["SPOCK_CACHE_DIR"] = os.path.join(ws, ".cache")
    cmd = [os.environ.get("SPOCK_BIN", "/home/claude/tools/spock"), "check", "--workers", "1", "inbox.spock"] + args
t = time.time()
try:
    p = subprocess.run(cmd, cwd=spec, capture_output=True, text=True, timeout=900)
    out, code = p.stdout + p.stderr, p.returncode
except subprocess.TimeoutExpired as e:
    out, code = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or ""), "timeout"
dt = time.time() - t
lines = [l for l in out.splitlines() if not l.startswith("Picked up ")]
out = "\n".join(lines)
snap = {}
for f in sorted(os.listdir(spec)):
    p2 = os.path.join(spec, f)
    if os.path.isfile(p2) and (f.endswith(".tla") or f.endswith(".cfg") or f.endswith(".spock")):
        snap[f] = open(p2).read()
n = sum(1 for _ in open(os.path.join(ws, ".log/runs.jsonl"))) if os.path.exists(os.path.join(ws, ".log/runs.jsonl")) else 0
with open(os.path.join(ws, ".log/runs.jsonl"), "a") as fh:
    fh.write(json.dumps({"n": n + 1, "phase": phase, "time": t, "secs": round(dt, 2), "args": args,
                         "exit": code, "output": out[-20000:], "files": snap}) + "\n")
print(out[-12000:])
print(f"[check exit={code} secs={dt:.1f}]")
