# What `crates/consensus/src/kvs.rs` should do

A key-value store with snapshot isolation. Each transaction works on a private snapshot of
the store, and committing installs its writes unless a write it conflicts with was
committed after its snapshot was taken (first committer wins).

## Operations (all on `Store`)

- `begin(t)` opens transaction `t` with a snapshot of the committed store. A transaction
  that is already open can't be opened again (`AlreadyOpen`).
- Within an open transaction, reads see the snapshot plus the transaction's own writes.
  - `insert(t, k, v)` adds a key that is absent in the transaction's view (`Exists` if it
    is present).
  - `update(t, k, v)` changes a key that is present in the view to a different value
    (`Missing` if absent, `Unchanged` if the value is the same).
  - `delete(t, k)` removes a key that is present in the view (`Missing` if absent).
- `rollback(t)` closes the transaction and discards its writes.
- `commit(t)` closes the transaction and installs every key it wrote, with the value in its
  view (a deleted key is removed), unless another transaction committed a write to one of
  those keys after `t` began: then it fails with `Conflict`, installs nothing, and stays
  open.
- Any operation on a transaction that isn't open fails with `NotOpen`.
- A failed operation changes nothing.

Observers: `get(k)` (the committed store), `is_open(t)`, `read(t, k)` (the transaction's
view), `written(t)` (the keys `t` wrote), and `missed(t)` (the keys others committed since
`t` began).

## What must hold

- A transaction never sees another transaction's uncommitted writes, nor commits made after
  it began.
- Two transactions that overlap in time and both write a key can't both commit.
- A committed transaction's writes are all installed together; a failed or rolled-back one
  installs none.

## Size to test at

Two transactions, two keys and two values are enough to show every behavior this
implementation has.
