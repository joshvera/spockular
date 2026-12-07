---
name: spock-drive
description: Stage 3 of the Spock loop - write a typed driver that replays Spock cases against an implementation and reports its real state and refusals. Use when writing a driver from spock types --lang rust or adding logging so spock trace can check a system.
---

# drive: replay inputs, observe the real system

1. **Generate the types.** `spock types spec.spock --model M --lang rust`
   gives `Action`, `State`, `Observation`, a `Driver` trait, `dispatch` and
   `Action::all()`. Check the generated file in, and test that it is current.
2. **Each step returns one of three outcomes:**
   - `Applied::Took`: the system accepted the input;
   - `Applied::Refused(reason)`: the *system* refused it. This is a verdict
     on the system, judged by `spock trace --strict`;
   - `Applied::Unsupported(reason)`: the driver can't express this input; the
     case is skipped and counted, never judged.
   `Err(DriverError)` is the driver's own failure (unknown node, crash) and
   aborts the run. Never turn a driver error into a refusal or the reverse.
3. **Environment refusals live apart.** The driver plays the environment the
   model describes (message sets, delivery). Refusals it makes on the
   environment's behalf (delivering a message never sent) go in one clearly
   labelled module; every other refusal must come from the system.
4. **Observe, don't predict.** `observe` reads the system's state through its
   public interface. Never fill an observation from the model, the input, or a
   default; leave a field out (`None`) if it truly can't be seen. Use only the
   system's public API, never its internals or test-only hooks.
5. **Trace lines.** After init and after each step, write a JSON line:
   `{"action": ..., "args": [...], "state": {...}}` (the first line has only
   `state`). For a refused input in strict mode write
   `{"refused": true, "action": ..., "args": [...]}` and no state.
6. **Logging for a real system** (not sans-IO): follow the logging playbook in
   this plugin's `playbooks/logging.md` - name the action and outcome, log every
   parameter including the node, log in-body choices, and test with a log that
   should be rejected.
