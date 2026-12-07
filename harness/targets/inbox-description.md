# What `crates/consensus/src/inbox.rs` should do

An inbox poller with at-least-once delivery, and task handlers that apply each row once.

## How it works

- Producers append rows to the inbox with `admit(task)`. A row's id is its index in arrival
  order, and each row is for one task.
- A poll serves up to `batch` unacked rows, starting at the cursor, and delivers them in
  order to their tasks.
  - `poll()`: every served row is delivered, then all of them are acked, and the cursor moves
    past them. With nothing unacked, it does nothing and returns `None`.
  - `poll_failing_after(k)`: the first `k` served rows are delivered, then the poll fails
    (the poller crashes, or the ack fails). Nothing is acked and the cursor doesn't move, so
    the next poll serves the same rows again. It returns `None` without doing anything if
    fewer than `k` rows are unacked.
- Each task applies a row at most once, however often it is delivered. To do that, it
  remembers the rows it applied most recently in a bounded window. Only rows a poll served
  can come back, so a window as large as `batch` per task is enough.

Observers: `rows()`, `cursor()`, `failures()` (polls that failed), and
`tasks.applied(row)` (how many times the row was applied).

## What must hold

- Every row is applied at most once, through any mix of successful and failing polls.
- Every row a successful poll acked was applied exactly once.
- Rows are delivered in arrival order, and the cursor never moves backwards or past an
  unacked row.

## Size to test at

Two tasks, a batch of 2, up to about 6 rows and up to 2 failed polls are enough to show
every behavior this implementation has. Bugs in the window show only after it fills and
wraps, so they need more rows than one batch.
