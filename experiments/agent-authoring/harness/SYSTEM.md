# The system: Raft leader election

`impl/src/lib.rs` is a Rust implementation of leader election from Raft, without log
replication (leaders append entries to their own log only, which exercises the
"candidate's log is at least as up to date" check). Read it; it is the ground truth.
Your model must describe what this code does, not what the Raft paper says.

## Environment the code runs in

- A fixed cluster of nodes with ids `0..cluster_size`. All nodes start with `Node::new`.
- The runtime calls, at any time and for any node: `timeout()`, `client_append()`, or
  `handle(msg)` for some message that was sent earlier. Each call runs atomically.
- Every message returned is sent. The network may delay, reorder, duplicate or drop any
  message. A `RequestVote` is a broadcast (any node may receive it); a `Vote` is meant for
  `to`, but `handle` is written to ignore messages not addressed to it, so delivering it
  only to `to` is fine.

## Bounds for model checking (fixed; use exactly these)

- 3 nodes.
- `timeout()` is only called on a node whose `term` is below 2 (so terms stay in 0..=2).
- `client_append()` is only called on a node whose log has fewer than 1 entry.
- No other bounds. Do not add constraints that remove behaviors the code and network allow.

## Invariants to check (all four, as state invariants)

1. **ElectionSafety**: no two different nodes are both `Leader` in the same term.
2. **OneVotePerTerm**: no node has ever sent `Vote { granted: true }` to two different
   candidates in the same term.
3. **VotesBacked**: if node `c` is a `Candidate` or `Leader` and `n != c` is in `c.votes`,
   then `n` has sent `Vote { term: c.term, to: c, granted: true }`.
4. **LeaderMajority**: a `Leader`'s `votes` holds a strict majority of the nodes.
