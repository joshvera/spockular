---- MODULE Raft ----
EXTENDS Naturals, Sequences, FiniteSets
N == {0,1,2}
NONE == 3
VARIABLES role, term, votedFor, votes, log, msgs
vars == <<role, term, votedFor, votes, log, msgs>>

Init == /\ role = [n \in N |-> "Follower"]
        /\ term = [n \in N |-> 0]
        /\ votedFor = [n \in N |-> NONE]
        /\ votes = [n \in N |-> {}]
        /\ log = [n \in N |-> <<>>]
        /\ msgs = {}

LastTerm(n) == IF log[n] = <<>> THEN 0 ELSE log[n][Len(log[n])]

Timeout(n) ==
  /\ term[n] < 2
  /\ role[n] # "Leader"
  /\ term' = [term EXCEPT ![n] = @ + 1]
  /\ role' = [role EXCEPT ![n] = "Candidate"]
  /\ votedFor' = [votedFor EXCEPT ![n] = n]
  /\ votes' = [votes EXCEPT ![n] = {n}]
  /\ msgs' = msgs \cup {[type |-> "RV", term |-> term[n] + 1, from |-> n,
                         llt |-> LastTerm(n), lli |-> Len(log[n])]}
  /\ UNCHANGED log

ClientAppend(n) ==
  /\ Len(log[n]) < 1
  /\ role[n] = "Leader"
  /\ log' = [log EXCEPT ![n] = Append(@, term[n])]
  /\ UNCHANGED <<role, term, votedFor, votes, msgs>>

HandleRV(n, m) ==
  /\ m.from # n
  /\ LET higher == m.term > term[n]
         t == IF higher THEN m.term ELSE term[n]
         vf == IF higher THEN NONE ELSE votedFor[n]
         utd == m.llt > LastTerm(n) \/ (m.llt = LastTerm(n) /\ m.lli >= Len(log[n]))
         g == m.term = t /\ (vf = NONE \/ vf = m.from) /\ utd
     IN /\ term' = [term EXCEPT ![n] = t]
        /\ role' = [role EXCEPT ![n] = IF higher THEN "Follower" ELSE @]
        /\ votes' = [votes EXCEPT ![n] = IF higher THEN {} ELSE @]
        /\ votedFor' = [votedFor EXCEPT ![n] = IF g THEN m.from ELSE vf]
        /\ msgs' = msgs \cup {[type |-> "V", term |-> t, from |-> n, to |-> m.from, granted |-> g]}
  /\ UNCHANGED log

HandleV(n, m) ==
  /\ m.to = n
  /\ LET higher == m.term > term[n]
         t == IF higher THEN m.term ELSE term[n]
         r1 == IF higher THEN "Follower" ELSE role[n]
         v1 == IF higher THEN {} ELSE votes[n]
         ok == r1 = "Candidate" /\ m.term = t /\ m.granted
         v2 == IF ok THEN v1 \cup {m.from} ELSE v1
         r2 == IF ok /\ 2 * Cardinality(v2) > 3 THEN "Leader" ELSE r1
     IN /\ term' = [term EXCEPT ![n] = t]
        /\ role' = [role EXCEPT ![n] = r2]
        /\ votes' = [votes EXCEPT ![n] = v2]
        /\ votedFor' = [votedFor EXCEPT ![n] = IF higher THEN NONE ELSE @]
  /\ UNCHANGED <<log, msgs>>

Next == \/ \E n \in N : Timeout(n) \/ ClientAppend(n)
        \/ \E n \in N, m \in msgs : IF m.type = "RV" THEN HandleRV(n, m) ELSE HandleV(n, m)

Spec == Init /\ [][Next]_vars

ElectionSafety == \A a, b \in N : (a # b /\ role[a] = "Leader" /\ role[b] = "Leader") => term[a] # term[b]
OneVotePerTerm == \A m1, m2 \in msgs :
   (m1.type = "V" /\ m2.type = "V" /\ m1.granted /\ m2.granted /\ m1.from = m2.from /\ m1.term = m2.term)
   => m1.to = m2.to
VotesBacked == \A c \in N : role[c] \in {"Candidate","Leader"} =>
   \A n \in votes[c] : n # c =>
     \E m \in msgs : m.type = "V" /\ m.from = n /\ m.to = c /\ m.term = term[c] /\ m.granted
LeaderMajority == \A c \in N : role[c] = "Leader" => 2 * Cardinality(votes[c]) > 3
====
