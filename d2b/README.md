# D2b diff hint: offline scoring over eval run 3a

`score.py` scores rankings of a target's frozen witnesses (goals) against eval 3a's
recorded per-witness kills. Rule and baselines are in the script's docstring and in
docs/ablation.md; the paid step (one single-turn agent call per mutant, about $70-250)
would add `RANKINGS.jsonl` as a third argument.

```console
$ python3 -I d2b/score.py EVAL_3A_DIR CONFORMANCE_TESTBED > d2b/baseline.json
```

## Result before any agent call (2026-12-06)

221 units (mutants with a killing witness, panics count as kills); excluded: 44
unviable, 9 no kill, 2 killed only by walks.

| Ranker | Mean first-kill rank | Killing goal ranked first | Mean APFD |
|---|---|---|---|
| Spock default order | 2.58 | 151 / 221 | 0.920 |
| Name match (driver method reaches the mutated item) | 2.09 | 178 / 221 | 0.936 |

Name match beats the default order on 43 mutants and loses on 3 (sign test p < 0.001),
in 7 of 9 targets.

**The agent arm can't pass.** The pass rule needs the agent to beat name match by a
median of at least 1 rank. Name match already ranks a killing goal first on 178 of 221
units (81%), where no ranker can gain, so the median gain of any ranker is 0. Under the
rule, a tie with baseline (ii) means the idea belongs in Spock as a deterministic
ordering, not in Spockular as a skill. No agent calls were made.
