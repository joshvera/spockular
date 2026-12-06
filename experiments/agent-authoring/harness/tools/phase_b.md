# Phase B: a change to the implementation

A colleague changed `Node::handle` in `impl/src/lib.rs` (the file is now updated). The
diff:

```diff
             Msg::Vote { term, from, to, granted } => {
                 if to != self.id {
                     return Vec::new();
                 }
                 self.observe_term(term);
-                if self.role == Role::Candidate && term == self.term && granted {
+                if self.role == Role::Candidate && granted {
                     self.votes.insert(from);
```

Update your model so it describes the code as it now is. Keep the same bounds and the same
four invariants (do not change their meaning). Check it with `./check`, and report what the
checker says: which invariant fails, if any, and the length of the counterexample.
