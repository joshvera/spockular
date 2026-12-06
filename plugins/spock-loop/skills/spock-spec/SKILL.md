---
name: spock-spec
description: Stage 1 of the Spock loop - write a Spock model of a system's intended behavior that a conformance suite can drive and observe. Use when writing or revising a .spock spec that tests will be generated from.
---

# spec: model what the tests can drive and see

Read `spock skill` for the language. This is about shaping the model for
testing.

1. **Model the intent, not the code.** Start from the protocol description,
   docs and invariants. Read the code to learn its interface (what calls exist,
   what state can be observed), not to copy its conditions. A model transcribed
   from the code agrees with the code's bugs.
2. **One action per input the test controls.** Every call the driver can make
   becomes an action, with every choice as a parameter (which node, which
   message, which value). Lift choices out of the body (`any`, `choose`) into
   parameters, so a case names them and a log line can carry them.
3. **Messages and environment as state.** If the system is sans-IO, the test
   plays the network: keep sets of messages ever sent, and make delivery an
   action parameter guarded by `require m in self.sent`. Losing, reordering and
   duplicating then come for free.
4. **One `require` per rule.** Each rule of the protocol is its own `require`
   with a comment naming the rule. Test generation makes one case per guard
   (and per part of a conjunction), so separate guards give separate cases.
5. **Observable state.** Fields should be things the driver can read back from
   the system (or keep itself, for the environment). A field nothing observes
   can't be checked.
6. **Invariants from the intent.** Write the safety properties the description
   states as invariants, check a small model, and make sure each can fail:
   remove a `require` and see `spock check` report it (then put it back).
7. **Small model first.** The smallest constants that show every behavior
   (e.g. three nodes, two values, a few rounds). Keep `spock check` under a
   few seconds; test generation searches the same space.

Check with `spock check spec.spock --model NAME`. Exit 0 is required before
generating cases.
