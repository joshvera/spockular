# Base-rate reruns: capped triage2 runs at 90 minutes

Pre-registered amendment in docs/ablation.md (2026-12-09): every triage2 run in
`results/base/` that hit the 45-minute cap and is not `found` is rerun once; the rerun's
score replaces the capped one for the 25% rule. Opus t2-driver is kept, not rerun: its
`.scratch` void was its own `ws/.scratch_tn.py`, a false positive of the old audit rule.

Conditions differ from `results/base/` in three ways, so compare with care:
- `--wall-mins 90` (base: 45).
- The agent gets the target's env, `SPOCK_VM=1` (02e51c3). Base runs didn't, so the
  agents' own suite runs took 115-1,844 s against ~75 s for the judge.
- `--prewarm` (c68c42f): the suite is built before the clock starts.

Same prompt, units, models and seeds. Load per run is in `rerun.log`.
