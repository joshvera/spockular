import json, os, subprocess, sys, shutil
S = os.environ.get("SPOCK_BIN", "spock")
cases_dir, out = sys.argv[1], sys.argv[2]
res = []
for f in sorted(os.listdir(cases_dir)):
    if f == "goals.json": continue
    c = json.load(open(f"{cases_dir}/{f}"))
    d = f"/tmp/rp/{f[:-5]}"; shutil.rmtree(d, ignore_errors=True)
    n = int(subprocess.run(["sim/target/release/sim", "replay", f"{cases_dir}/{f}", d], capture_output=True, text=True).stdout)
    rej_w = rej_g = 0
    for k in range(n):
        t = f"{d}/{k}.jsonl"
        if subprocess.run([S, "trace", "wrong.spock", t], capture_output=True).returncode == 14: rej_w += 1
        if subprocess.run([S, "trace", "good.spock", t], capture_output=True).returncode == 14: rej_g += 1
    res.append({"case": f, "family": c["family"], "action": c["action"], "resolutions": n, "wrong_rejects": rej_w, "good_rejects": rej_g})
json.dump(res, open(out, "w"), indent=1)
tot = len(res)
some = sum(1 for r in res if r["wrong_rejects"] > 0); allr = sum(1 for r in res if r["resolutions"] and r["wrong_rejects"] == r["resolutions"])
good_bad = sum(1 for r in res if r["good_rejects"] > 0)
print(f"cases={tot} caught_by_some_resolution={some} caught_by_every_resolution={allr} good_model_rejects_some={good_bad}")
for r in res:
    if r["wrong_rejects"]: print(r)
