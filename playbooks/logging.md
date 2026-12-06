# Logging playbook for agents

**Status: unevidenced guidance.** These rules come from the project report
"What trace logs should record" (2026-12-06, field ablations on four Spock
specs plus prior art). Rules 1-6 and 12 were measured there; 7-11 were not, as
the table says. No agent ablation has tested this playbook. It is exercised
inside the Spock loop skill's drive and trace stages (docs/ablation.md,
Ablation 3), not ablated on its own.

Use it when writing a log-to-spec mapper or adding log lines to an
implementation so `spock trace` can check it.

## Twelve rules, ordered by measured effect

| # | Rule | Evidence |
|---|---|---|
| 1 | Name the action, and the outcome when one call can end several ways (`poll_ok` vs `poll_fails`). | Inbox poll lines without a name: 1 → 79,533, and an impossible poll accepted. |
| 2 | Log every action parameter, including the node taking the step, in the line itself. | Per-acceptor Paxos logs without the acceptor: over 1M states. Inbox admit without task: 4,096. |
| 3 | For a choice made inside the action body (`any`, `choose`), log its value or the state key it writes (`max_bal[a1]`), or lift the choice into a parameter in the spec. | 72,046 → 52. The Multi-Paxos testbed spec lifts every choice into `next`'s parameters and leaves 1 candidate with full args. |
| 4 | Across logs, put an id on every send and the same id on its receive. Treat ids as order, not as a width fix. | Split inbox logs without ids accepted an extra poll. Ids moved Paxos width 1.2x. |
| 5 | Log values the state already implies, and make the mapper check them. | EWD998 q/color: zero width cost, 10 kills. |
| 6 | A mapper must not discard a line field unless it marks the discard as intended. | The shipped EWD998 mapper drops four fields, two of them silently costing kills. |
| 7 | Log identities, not counts, and constant-size values (lengths, indices) instead of large contents. | Two-phase commit's TM counted "prepared" messages and double-counted a resend ([Merz slides](https://www.uni-muenster.de/IFIP-WG22/Web/meeting/Aachen25/merz-slides.pdf)). CCF logged log length, not entries ([arXiv 2406.17455](https://arxiv.org/html/2406.17455v1)). A summary field's width cost is **not measured** in Spock. |
| 8 | For single-trace runs, record refused inputs as `{"refused": true, ...}` lines. | Judged against the candidate set, so a wide set turns them `inconclusive` (exit 18). `--log` and `--depth-first` refuse `--strict`, so multi-log runs cannot use them today. |
| 9 | Give each log a per-line sequence number and a defined first line. | Makes a dropped line or rotated log an input error, not a false divergence. TraceLink cannot validate rotated logs or logs missing events ([TraceLink](https://www.cs.ubc.ca/~bestchai/papers/oopsla25-trace-link.pdf)). **Not measured.** Every measured log starts with `{"state": {}}`, which is itself a field choice. |
| 10 | Carry an incarnation or epoch on each line, or write a restart line. | A per-node log spanning a restart joins two lives of the node, and lost volatile state will look like a divergence. **Not measured.** |
| 11 | Decide what to log about hidden actions (a loss counter, or a line after the fact). | None of the four measured specs declares `hidden`. **No data.** |
| 12 | Test the logging with a rejecting log, not only a matching one. | Rejecting logs are the expensive case and the one where detection is lost. |

## The loop

1. Run `spock trace` on a log that should match **and** on a log that should
   be rejected (rule 12). A setup that only ever sees matching logs cannot
   tell you whether it detects anything.
2. Read the per-line report (`lines[]`) and the trace lints. Find the first
   line that forks (two or more distinct successors), not the widest line.
   The widest line is often downstream of the cause.
3. Diagnose with one of three cases:
   - a parameter is missing: log it;
   - the action or outcome is ambiguous: name it;
   - parameters agree but the state differs: log the written key
     (`field[key]`), or lift the choice into a parameter in the spec.
4. Edit the instrumentation or the mapper, then re-run both logs.
5. Stop when the candidate widths are small and the rejecting log is
   rejected, and when the mutant tier kills what the full-field log kills.

## Judgment calls the agent owns

- **Check-only fields.** These are values the state already implies (rule 5).
  They cost no width but catch bugs only if the mapper checks them (EWD998's
  q and color fields: zero width, 10 kills). Decide which are worth the log
  volume.
- **Log the choice or lift it.** Lifting an internal `any`/`choose` into a
  parameter makes the spec, log and mapper simpler, but it changes the spec.
  Do it only when the choice is a real input to the step.
- **Benign or persistent ambiguity.** A fork that the next few lines resolve,
  or candidates that differ only in variables nothing reads later, is
  harmless; leave it. A fork whose width persists and multiplies is the one
  to fix.
- **Interleaving across logs.** The fork report cannot see this. Use send and
  receive ids (rule 4), and treat them as order, not as a width fix.

## Dependencies on Spock

The loop needs `lines[]` computed over every candidate state, the trace lints
(`trace-field-ignored`, `trace-arg-unbound`, `trace-choice-unlogged`) and the
field-ablation generator. Those are deterministic and belong in Spock; they
are tracked by the trace logging work there, not here. Until they land, steps
2 and 3 run on raw `spock trace` output.
