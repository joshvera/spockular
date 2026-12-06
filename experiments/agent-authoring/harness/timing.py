#!/usr/bin/env python3
"""Time each run's final phase-A model: 3 runs, 1 worker, Spock without its cache.

usage: timing.py OUT.json RUN [RUN ...]     (e.g. timing.py timing.json r1 r2 ... s6)
Reads runs/<RUN>/final-phase-a/. Tool paths come from TLC_JAR and SPOCK_BIN.
"""
import json, os, re, statistics, subprocess, sys, time

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "runs")
tlc = os.environ.get("TLC_JAR", "tla2tools.jar")
spock = os.environ.get("SPOCK_BIN", "spock")
out = []
for r in sys.argv[2:]:
    d = os.path.join(root, r, "final-phase-a")
    files = os.listdir(d)
    tla = [f for f in files if f.endswith(".tla")]
    if tla:
        cfg = tla[0][:-4] + ".cfg"
        cmd = ["java", "-XX:+UseParallelGC", "-cp", tlc, "tlc2.TLC", "-workers", "1",
               "-cleanup", "-config", cfg, tla[0]]
    else:
        sp = [f for f in files if f.endswith(".spock")][0]
        cmd = [spock, "check", "--workers", "1", "--no-cache", sp]
        if r == "s4":  # s4's file also holds its sanity model `wide`
            cmd += ["--model", "inbox"]
    times, distinct = [], None
    for _ in range(3):
        t = time.time()
        p = subprocess.run(cmd, cwd=d, capture_output=True, text=True)
        times.append(time.time() - t)
        m = re.findall(r"(\d[\d,]*) distinct states", p.stdout + p.stderr)
        distinct = m[-1] if m else None
        assert p.returncode == 0, (r, p.stdout[-500:], p.stderr[-500:])
    out.append({"run": r, "median_s": round(statistics.median(times), 2),
                "times": [round(x, 2) for x in times], "distinct": distinct})
    print(out[-1], flush=True)
json.dump(out, open(sys.argv[1], "w"), indent=1)
