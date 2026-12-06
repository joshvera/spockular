---- MODULE Raft ----
EXTENDS Integers, Sequences, FiniteSets

CONSTANTS N, MaxTerm, MaxLog
Nodes == 0..(N-1)
None == -1

VARIABLES role, term, votedFor, votes, log, msgs
vars == <<role, term, votedFor, votes, log, msgs>>

LastLogTerm(n) == IF Len(log[n]) = 0 THEN 0 ELSE log[n][Len(log[n])]

Init ==
  /\ role = [n \in Nodes |-> "Follower"]
  /\ term = [n \in Nodes |-> 0]
  /\ votedFor = [n \in Nodes |-> None]
  /\ votes = [n \in Nodes |-> {}]
  /\ log = [n \in Nodes |-> <<>>]
  /\ msgs = {}

\* timeout(): only called when term < MaxTerm. A leader's call is a no-op.
Timeout(n) ==
  /\ term[n] < MaxTerm
  /\ role[n] # "Leader"
  /\ term' = [term EXCEPT ![n] = term[n] + 1]
  /\ role' = [role EXCEPT ![n] = "Candidate"]
  /\ votedFor' = [votedFor EXCEPT ![n] = n]
  /\ votes' = [votes EXCEPT ![n] = {n}]
  /\ msgs' = msgs \cup {[type |-> "RequestVote", term |-> term[n] + 1, from |-> n,
                         lastLogTerm |-> LastLogTerm(n), lastLogIndex |-> Len(log[n])]}
  /\ UNCHANGED log

ClientAppend(n) ==
  /\ Len(log[n]) < MaxLog
  /\ role[n] = "Leader"
  /\ log' = [log EXCEPT ![n] = Append(log[n], term[n])]
  /\ UNCHANGED <<role, term, votedFor, votes, msgs>>

\* handle(RequestVote) at node n (n # from; from == n is a no-op)
HandleRequestVote(n, m) ==
  /\ m.type = "RequestVote"
  /\ m.from # n
  /\ LET obs == m.term > term[n]
         t == IF obs THEN m.term ELSE term[n]
         vf == IF obs THEN None ELSE votedFor[n]
         upToDate == \/ m.lastLogTerm > LastLogTerm(n)
                     \/ (m.lastLogTerm = LastLogTerm(n) /\ m.lastLogIndex >= Len(log[n]))
         granted == /\ m.term = t
                    /\ (vf = None \/ vf = m.from)
                    /\ upToDate
     IN /\ term' = [term EXCEPT ![n] = t]
        /\ role' = [role EXCEPT ![n] = IF obs THEN "Follower" ELSE role[n]]
        /\ votes' = [votes EXCEPT ![n] = IF obs THEN {} ELSE votes[n]]
        /\ votedFor' = [votedFor EXCEPT ![n] = IF granted THEN m.from ELSE vf]
        /\ msgs' = msgs \cup {[type |-> "Vote", term |-> t, from |-> n, to |-> m.from,
                               granted |-> granted]}
        /\ UNCHANGED log

HandleVote(n, m) ==
  /\ m.type = "Vote"
  /\ m.to = n
  /\ LET obs == m.term > term[n]
         t == IF obs THEN m.term ELSE term[n]
         r == IF obs THEN "Follower" ELSE role[n]
         vs == IF obs THEN {} ELSE votes[n]
         vf == IF obs THEN None ELSE votedFor[n]
         acc == r = "Candidate" /\ m.term = t /\ m.granted
         vs2 == IF acc THEN vs \cup {m.from} ELSE vs
         r2 == IF acc /\ 2 * Cardinality(vs2) > N THEN "Leader" ELSE r
     IN /\ term' = [term EXCEPT ![n] = t]
        /\ role' = [role EXCEPT ![n] = r2]
        /\ votes' = [votes EXCEPT ![n] = vs2]
        /\ votedFor' = [votedFor EXCEPT ![n] = vf]
        /\ UNCHANGED <<log, msgs>>

Next ==
  \/ \E n \in Nodes : Timeout(n) \/ ClientAppend(n)
  \/ \E n \in Nodes, m \in msgs : HandleRequestVote(n, m) \/ HandleVote(n, m)

Spec == Init /\ [][Next]_vars

\* Invariants
ElectionSafety ==
  \A a, b \in Nodes : (a # b /\ role[a] = "Leader" /\ role[b] = "Leader") => term[a] # term[b]

OneVotePerTerm ==
  \A m1, m2 \in msgs :
    (m1.type = "Vote" /\ m2.type = "Vote" /\ m1.granted /\ m2.granted
      /\ m1.from = m2.from /\ m1.term = m2.term) => m1.to = m2.to

VotesBacked ==
  \A c \in Nodes : role[c] \in {"Candidate", "Leader"} =>
    \A n \in votes[c] \ {c} :
      [type |-> "Vote", term |-> term[c], from |-> n, to |-> c, granted |-> TRUE] \in msgs

LeaderMajority ==
  \A c \in Nodes : role[c] = "Leader" => 2 * Cardinality(votes[c]) > N

TypeOK ==
  /\ role \in [Nodes -> {"Follower", "Candidate", "Leader"}]
  /\ term \in [Nodes -> 0..MaxTerm]
====
