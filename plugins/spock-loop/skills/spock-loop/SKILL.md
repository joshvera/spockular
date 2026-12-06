---
name: spock-loop
description: Build a model-driven conformance suite for a system with Spock - write the spec, generate test cases from it, drive them through a typed driver, validate with spock trace, and reflect on failures. Use when asked to test an implementation against a Spock spec, write a spec for existing code, or build conformance tests with Spock.
---

# The Spock loop

**Status: unevidenced.** Spockular keeps this bundle only if it passes
docs/ablation.md (Ablation 3). `spock skill` covers the language; this covers
the workflow around it, using Spock's test-generation features.

The goal is a suite that fails when the system is wrong and passes when it is
right. The model gives the tests; the tests drive the system; `spock trace`
judges what the system did. Nothing the model predicts is copied into what a
test observes.

Work through five stages. Each has its own skill; load it when you reach it.

1. **spec** (`spock-spec`): a model of the *intended* behavior, at the level
   of the inputs a test can control and the state a test can observe.
2. **cases** (`spock-cases`): generated inputs - a shortest behavior per
   action, per guard, per wrong write, plus seeded random walks.
3. **drive** (`spock-drive`): a typed driver from `spock types --lang rust`
   that replays only the inputs and reports the system's real state and its
   refusals.
4. **trace** (`spock-trace`): every replay goes to `spock trace --strict`.
5. **reflect** (`spock-reflect`): on a failure, decide whether the model, the
   driver or the system is wrong; on a pass, make sure the suite can fail.

Loop back from reflect to whichever stage it implicates. Stop when:

- the suite passes on the system as given, in a time you can afford to run on
  every change;
- every action and every guard of the model has a case, or you know why not;
- deliberately broken copies of the system (one comparison flipped, one write
  dropped, one refusal made unconditional, in each action's code path) fail
  the suite.

Don't stop at "the suite passes". A suite that passes against everything is
the most common failure of this loop.
