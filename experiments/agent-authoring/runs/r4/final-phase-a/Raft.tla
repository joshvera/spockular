---- MODULE Raft ----
EXTENDS Integers, Sequences, FiniteSets

N == 3
Nodes == 0..(N-1)
Nil == -1
MaxTerm == 2
MaxLog == 1

VARIABLES role, term, votedFor, votes, log, rvMsgs, voteMsgs
vars == <<role, term, votedFor, votes, log, rvMsgs, voteMsgs>>

LastLogTerm(i) == IF Len(log[i]) = 0 THEN 0 ELSE log[i][Len(log[i])]

Init ==
  /\ role = [i \in Nodes |-> "Follower"]
  /\ term = [i \in Nodes |-> 0]
  /\ votedFor = [i \in Nodes |-> Nil]
  /\ votes = [i \in Nodes |-> {}]
  /\ log = [i \in Nodes |-> <<>>]
  /\ rvMsgs = {}
  /\ voteMsgs = {}

\* timeout(): only called when term < 2; a leader's call is a no-op.
Timeout(i) ==
  /\ term[i] < MaxTerm
  /\ role[i] /= "Leader"
  /\ term' = [term EXCEPT ![i] = term[i] + 1]
  /\ role' = [role EXCEPT ![i] = "Candidate"]
  /\ votedFor' = [votedFor EXCEPT ![i] = i]
  /\ votes' = [votes EXCEPT ![i] = {i}]
  /\ rvMsgs' = rvMsgs \cup {[term |-> term[i] + 1, from |-> i,
                             lastLogTerm |-> LastLogTerm(i),
                             lastLogIndex |-> Len(log[i])]}
  /\ UNCHANGED <<log, voteMsgs>>

\* client_append(): only called when log has < 1 entry; non-leader is a no-op.
ClientAppend(i) ==
  /\ Len(log[i]) < MaxLog
  /\ role[i] = "Leader"
  /\ log' = [log EXCEPT ![i] = Append(log[i], term[i])]
  /\ UNCHANGED <<role, term, votedFor, votes, rvMsgs, voteMsgs>>

\* handle(RequestVote) at node i (any node may receive a broadcast).
HandleRequestVote(i, m) ==
  /\ m.from /= i
  /\ LET newer == m.term > term[i]
         t1 == IF newer THEN m.term ELSE term[i]
         vf1 == IF newer THEN Nil ELSE votedFor[i]
         upToDate == \/ m.lastLogTerm > LastLogTerm(i)
                     \/ /\ m.lastLogTerm = LastLogTerm(i)
                        /\ m.lastLogIndex >= Len(log[i])
         granted == /\ m.term = t1
                    /\ (vf1 = Nil \/ vf1 = m.from)
                    /\ upToDate
     IN /\ term' = [term EXCEPT ![i] = t1]
        /\ role' = [role EXCEPT ![i] = IF newer THEN "Follower" ELSE role[i]]
        /\ votes' = [votes EXCEPT ![i] = IF newer THEN {} ELSE votes[i]]
        /\ votedFor' = [votedFor EXCEPT ![i] = IF granted THEN m.from ELSE vf1]
        /\ voteMsgs' = voteMsgs \cup {[term |-> t1, from |-> i, to |-> m.from,
                                       granted |-> granted]}
  /\ UNCHANGED <<log, rvMsgs>>

\* handle(Vote) at its addressee.
HandleVote(m) ==
  LET i == m.to
      newer == m.term > term[i]
      t1 == IF newer THEN m.term ELSE term[i]
      r1 == IF newer THEN "Follower" ELSE role[i]
      v1 == IF newer THEN {} ELSE votes[i]
      count == r1 = "Candidate" /\ m.term = t1 /\ m.granted
      v2 == IF count THEN v1 \cup {m.from} ELSE v1
      r2 == IF count /\ 2 * Cardinality(v2) > N THEN "Leader" ELSE r1
  IN /\ term' = [term EXCEPT ![i] = t1]
     /\ role' = [role EXCEPT ![i] = r2]
     /\ votes' = [votes EXCEPT ![i] = v2]
     /\ votedFor' = [votedFor EXCEPT ![i] = IF newer THEN Nil ELSE votedFor[i]]
     /\ UNCHANGED <<log, rvMsgs, voteMsgs>>

Next ==
  \/ \E i \in Nodes : Timeout(i)
  \/ \E i \in Nodes : ClientAppend(i)
  \/ \E i \in Nodes, m \in rvMsgs : HandleRequestVote(i, m)
  \/ \E m \in voteMsgs : HandleVote(m)

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ role \in [Nodes -> {"Follower", "Candidate", "Leader"}]
  /\ term \in [Nodes -> 0..MaxTerm]

ElectionSafety ==
  \A i, j \in Nodes : (i /= j /\ role[i] = "Leader" /\ role[j] = "Leader")
                         => term[i] /= term[j]

OneVotePerTerm ==
  \A m1, m2 \in voteMsgs :
    (m1.granted /\ m2.granted /\ m1.from = m2.from /\ m1.term = m2.term)
      => m1.to = m2.to

VotesBacked ==
  \A c \in Nodes : role[c] \in {"Candidate", "Leader"} =>
    \A n \in votes[c] \ {c} :
      [term |-> term[c], from |-> n, to |-> c, granted |-> TRUE] \in voteMsgs

LeaderMajority ==
  \A i \in Nodes : role[i] = "Leader" => 2 * Cardinality(votes[i]) > N
====
