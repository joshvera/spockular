# Phase B: a change to the implementation

A colleague changed `Consumer::seen` in `impl/src/lib.rs` (the file is now updated). The
diff:

```diff
     fn seen(&self, id: MsgId) -> bool {
-        for i in 0..RING {
+        for i in 0..RING - 1 {
             if self.handled[i] == Some(id) {
                 return true;
             }
```

Update your model so it describes the code as it now is. Keep the same bounds and the same
four invariants (do not change their meaning). Check it with `./check`, and report what the
checker says: which invariant fails, if any, and the length of the counterexample.
