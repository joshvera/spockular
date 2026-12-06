# The system: an at-least-once inbox with a dedup ring

`impl/src/lib.rs` is a Rust broker and consumer. The broker redelivers each message
until it is acked; the consumer remembers the last few ids it handled in a ring so that it
applies each message's effect once. Read it; it is the ground truth. Your model must
describe what this code does.

## Environment the code runs in

- One `Broker` and one `Consumer`, both starting from `new()`.
- The runtime repeatedly does any of these, each atomically:
  - `broker.publish()`;
  - pick a batch `ids` that `broker.deliver(ids)` accepts (1 or 2 distinct unacked ids, in
    any order) and call `consumer.handle_batch(&ids)`; every id it returns is sent as an
    ack to the broker;
  - deliver an ack that was sent earlier: `broker.on_ack(id)`.
- Acks travel over a network that may delay, reorder, duplicate or drop them. Batches go
  straight from the broker to the consumer, and the same message may be delivered again
  and again while it is unacked.

## Bounds for model checking (fixed; use exactly these)

- `RING = 3`, `AHEAD = 2`, as in the code.
- `publish()` is only called while `next_id < 5` (at most 5 messages, ids 0..=4).
- No other bounds. Do not add constraints that remove behaviors the code and network allow.

## Invariants to check (all four, as state invariants)

1. **NoDuplicateEffects**: no id appears twice in `consumer.effects`.
2. **AckedWereApplied**: every published id the broker no longer holds in `unacked` is in
   `consumer.effects`.
3. **RingIsRecent**: the ids in `consumer.handled` (ignoring `None` and order) are exactly
   the last `min(RING, effects.len())` ids of `consumer.effects`.
4. **PublishWindow**: every id in `unacked` is below `next_id`, and `next_id` is at most
   the oldest unacked id plus `AHEAD` (or `next_id` itself when nothing is unacked).
