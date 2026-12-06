//! Leader election from Raft, without log replication.
//!
//! The node is sans-IO: the runtime calls `timeout`, `client_append` and `handle`,
//! and sends every message they return. The network may delay, reorder, duplicate
//! or drop any message; there is no other communication between nodes.

use std::collections::BTreeSet;

pub type NodeId = u8;
pub type Term = u32;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Role {
    Follower,
    Candidate,
    Leader,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Msg {
    RequestVote {
        term: Term,
        from: NodeId,
        last_log_term: Term,
        last_log_index: usize,
    },
    Vote {
        term: Term,
        from: NodeId,
        to: NodeId,
        granted: bool,
    },
}

pub struct Node {
    pub id: NodeId,
    /// Number of nodes in the cluster; node ids are 0..cluster_size.
    pub cluster_size: u8,
    pub role: Role,
    pub term: Term,
    pub voted_for: Option<NodeId>,
    /// Nodes that granted this node a vote in `term` (including itself).
    pub votes: BTreeSet<NodeId>,
    /// The term of each log entry, oldest first.
    pub log: Vec<Term>,
}

impl Node {
    pub fn new(id: NodeId, cluster_size: u8) -> Node {
        Node {
            id,
            cluster_size,
            role: Role::Follower,
            term: 0,
            voted_for: None,
            votes: BTreeSet::new(),
            log: Vec::new(),
        }
    }

    fn last_log_term(&self) -> Term {
        self.log.last().copied().unwrap_or(0)
    }

    /// The election timer fired: start an election in the next term.
    /// A leader's timer never fires.
    pub fn timeout(&mut self) -> Vec<Msg> {
        if self.role == Role::Leader {
            return Vec::new();
        }
        self.term += 1;
        self.role = Role::Candidate;
        self.voted_for = Some(self.id);
        self.votes = BTreeSet::from([self.id]);
        vec![Msg::RequestVote {
            term: self.term,
            from: self.id,
            last_log_term: self.last_log_term(),
            last_log_index: self.log.len(),
        }]
    }

    /// A client asks the leader to append an entry. Only a leader accepts.
    pub fn client_append(&mut self) -> bool {
        if self.role != Role::Leader {
            return false;
        }
        self.log.push(self.term);
        true
    }

    fn observe_term(&mut self, term: Term) {
        if term > self.term {
            self.term = term;
            self.role = Role::Follower;
            self.voted_for = None;
            self.votes.clear();
        }
    }

    /// Handle a message addressed to this node (RequestVote is a broadcast:
    /// every other node may receive it). Returns the messages to send.
    pub fn handle(&mut self, msg: Msg) -> Vec<Msg> {
        match msg {
            Msg::RequestVote { term, from, last_log_term, last_log_index } => {
                if from == self.id {
                    return Vec::new();
                }
                self.observe_term(term);
                let up_to_date = last_log_term > self.last_log_term()
                    || (last_log_term == self.last_log_term() && last_log_index >= self.log.len());
                let granted = term == self.term
                    && self.voted_for.map_or(true, |v| v == from)
                    && up_to_date;
                if granted {
                    self.voted_for = Some(from);
                }
                vec![Msg::Vote { term: self.term, from: self.id, to: from, granted }]
            }
            Msg::Vote { term, from, to, granted } => {
                if to != self.id {
                    return Vec::new();
                }
                self.observe_term(term);
                if self.role == Role::Candidate && term == self.term && granted {
                    self.votes.insert(from);
                    if 2 * self.votes.len() > self.cluster_size as usize {
                        self.role = Role::Leader;
                    }
                }
                Vec::new()
            }
        }
    }
}
