# Spockular

Agent-layer skills that sit on top of [Spock](https://github.com/joshvera/spock),
a model checker and test generator.

Spock itself stays deterministic: exact verdicts, typed interfaces, no hidden
state, and claims backed by machine-made mutants. Work that needs an LLM agent,
judgment, or nondeterminism lives here instead. Examples are mining invariants
from code with cited evidence, splitting a model into per-scenario models, and
reproducing a suspected bug against the real system.

Many of these ideas come from [Specular](https://github.com/specular-org/Specular),
an agent pipeline over TLA+ and TLC. Spockular is not a port of it. Each skill
is an experiment, and it stays only if an ablation shows it earns its keep:
removing it from the pipeline loses bugs, adds false alarms, or noticeably
slows getting a model right, scored by a rule fixed before any run.

See [docs/roadmap.md](docs/roadmap.md) for the plan and the ablation design.

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
