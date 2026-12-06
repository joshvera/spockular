---
name: spock-reflect
description: Stage 5 of the Spock loop - after a Spock conformance run, decide whether the model, driver or system is wrong on a failure, and check the suite can fail on a pass. Use after spock trace rejects or accepts a replay suite.
---

# reflect: blame the right artifact, then try to break it

## On a failure

A failure means the model, the driver or the system disagrees with the intended
behavior. Before editing:

1. Read the first failing line (spock-trace step 3): which input, which state,
   did the system do more or less than the model allows?
2. Run `spock check` on the model. A violation there is the model's.
3. Compare the three at the failing step - the model's guard or write, the
   system's code path, the driver's dispatch and observation - against the
   description or protocol. The artifact that disagrees with the intent is the
   one to fix.
4. **Never loosen the model or drop a check just to go green.** If you change
   the model, write down which rule of the intended behavior it was violating.

## On a pass

A pass is evidence only if a broken system fails. In a scratch copy of the
system (never the original), for each action's code path:

- flip one comparison (`<` for `<=`, `==` for `!=`);
- drop one write;
- make a refusal unconditional, or remove one.

Run the suite on each. Every variant that passes is a gap. Find why: no case
reaches the state (add a guard or write goal, a probe, or a longer walk), the
driver doesn't observe the field (observe it), or the model allows the variant
(it is too loose: tighten it against the intent). Delete the scratch copies
when done.

## Done

The suite passes on the system as given, reasonably fast, and the deliberate
breaks you tried fail it - or you can say why each surviving break is
equivalent to the original.
