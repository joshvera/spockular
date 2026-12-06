//! An at-least-once inbox: a broker redelivers messages until they are acked, and the
//! consumer remembers the ids it handled in a small ring so it applies each message's
//! effect once.
//!
//! Sans-IO. The runtime calls `Broker::publish`, `Broker::deliver`, `Consumer::handle_batch`
//! and `Broker::on_ack`. Acks travel over a network that may delay, reorder, duplicate or
//! drop them. Batches go straight from `deliver` to `handle_batch`.

use std::collections::BTreeSet;

pub type MsgId = u32;

/// How many handled ids the consumer remembers.
pub const RING: usize = 3;

/// How far ahead of the oldest unacked message the broker may publish. Must be at most
/// (RING + 1) / 2 for the ring to catch every redelivery.
pub const AHEAD: usize = 2;

pub struct Broker {
    /// The next id to publish; ids are published in order 0, 1, 2, ...
    pub next_id: MsgId,
    /// Published and not yet acked.
    pub unacked: BTreeSet<MsgId>,
}

impl Broker {
    pub fn new() -> Broker {
        Broker { next_id: 0, unacked: BTreeSet::new() }
    }

    /// The oldest id that may still be redelivered.
    fn low_water(&self) -> MsgId {
        self.unacked.first().copied().unwrap_or(self.next_id)
    }

    /// Publish the next message, unless that would put it AHEAD or more ids
    /// past the oldest unacked one.
    pub fn publish(&mut self) -> Option<MsgId> {
        if self.next_id >= self.low_water() + AHEAD as MsgId {
            return None;
        }
        let id = self.next_id;
        self.next_id += 1;
        self.unacked.insert(id);
        Some(id)
    }

    /// Pick a batch to deliver: the runtime may choose any 1 or 2 distinct unacked ids,
    /// in any order. Returns None if `ids` is not such a batch.
    pub fn deliver(&self, ids: &[MsgId]) -> Option<Vec<MsgId>> {
        let distinct: BTreeSet<_> = ids.iter().collect();
        if ids.is_empty() || ids.len() > 2 || distinct.len() != ids.len() {
            return None;
        }
        if !ids.iter().all(|id| self.unacked.contains(id)) {
            return None;
        }
        Some(ids.to_vec())
    }

    pub fn on_ack(&mut self, id: MsgId) {
        self.unacked.remove(&id);
    }
}

pub struct Consumer {
    /// Ring of the last RING handled ids.
    pub handled: [Option<MsgId>; RING],
    /// Where the next handled id goes in the ring.
    pub slot: usize,
    /// The effects applied so far, in order (stands for writes to a database).
    pub effects: Vec<MsgId>,
}

impl Consumer {
    pub fn new() -> Consumer {
        Consumer { handled: [None; RING], slot: 0, effects: Vec::new() }
    }

    fn seen(&self, id: MsgId) -> bool {
        for i in 0..RING - 1 {
            if self.handled[i] == Some(id) {
                return true;
            }
        }
        false
    }

    fn remember(&mut self, id: MsgId) {
        self.handled[self.slot] = Some(id);
        self.slot = (self.slot + 1) % RING;
    }

    /// Handle a batch in order, all in one atomic step. Returns the ids to ack.
    pub fn handle_batch(&mut self, batch: &[MsgId]) -> Vec<MsgId> {
        let mut acks = Vec::new();
        for &id in batch {
            if self.seen(id) {
                acks.push(id);
                continue;
            }
            self.effects.push(id);
            self.remember(id);
            acks.push(id);
        }
        acks
    }
}
