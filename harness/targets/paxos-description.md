# What `crates/consensus/src/paxos.rs` should do

It is single-decree Paxos in Lamport's form, with no explicit leaders or learners, written
sans-IO: each call takes one message and returns the reply or `None`, with no network,
clocks or threads. Your tests play the network: they decide which message is delivered to
whom, and when.

## Roles and messages

- Ballots are integers from 0 upward. `-1` (`NONE`) means "no ballot".
- **Phase 1a.** The leader of ballot `b` asks the acceptors to join `b`. Anyone may start
  a ballot, at any time; the message carries only `b`.
- **Phase 1b.** An acceptor that receives 1a for `b` joins `b` only if `b` is higher than
  every ballot it has joined before. Joining replies with a promise that carries its last
  vote: the ballot and value of its vote in the highest ballot it voted in, or none.
- **Phase 2a.** Once every acceptor of some quorum has promised in ballot `b`, the leader
  of `b` may propose a value `v`: any value if none of those promises carries a vote,
  otherwise the value of the vote in the highest ballot among them. A leader proposes at
  most once per ballot.
- **Phase 2b.** An acceptor that receives a 2a proposal for ballot `b` votes for it unless
  it has already joined a ballot higher than `b`. Voting also joins `b`.
- A value is **chosen** when every acceptor of some quorum has voted for it in the same
  ballot.

Quorums are the majorities of the acceptor set, so any two quorums share an acceptor.

## What must hold

- At most one value is ever chosen.
- An acceptor never votes in a ballot lower than one it has joined, and never joins a
  ballot that is not higher than every ballot it joined.
- A promise reports the acceptor's actual last vote.
- Refusing a message changes nothing.
- Messages can be delayed, duplicated, reordered or never delivered. A message that was
  never sent can't be delivered.

## Size to test at

Three acceptors, two values, ballots 0 to 2 are enough to show every behavior this
implementation has.
