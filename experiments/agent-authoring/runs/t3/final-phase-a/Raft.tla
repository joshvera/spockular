---- MODULE Raft ----
EXTENDS Naturals, Sequences, FiniteSets
N == {0,1,2}
NONE == 3
VARIABLES role, term, votedFor, votes, log, msgs
vars == <<role, term, votedFor, votes, log, msgs>>

LastT(l) == IF Len(l) = 0 THEN 0 ELSE l[Len(l)]

Init == /\ role = [n \in N |-> "Follower"]
        /\ term = [n \in N |-> 0]
        /\ votedFor = [n \in N |-> NONE]
        /\ votes = [n \in N |-> {}]
        /\ log = [n \in N |-> <<>>]
        /\ msgs = {}

Timeout(n) ==
  /\ term[n] < 2
  /\ role[n] # "Leader"
  /\ role' = [role EXCEPT ![n] = "Candidate"]
  /\ term' = [term EXCEPT ![n] = @ + 1]
  /\ votedFor' = [votedFor EXCEPT ![n] = n]
  /\ votes' = [votes EXCEPT ![n] = {n}]
  /\ msgs' = msgs \cup {[type |-> "RV", term |-> term[n] + 1, from |-> n,
                         llt |-> LastT(log[n]), lli |-> Len(log[n])]}
  /\ UNCHANGED log

ClientAppend(n) ==
  /\ Len(log[n]) < 1
  /\ role[n] = "Leader"
  /\ log' = [log EXCEPT ![n] = Append(@, term[n])]
  /\ UNCHANGED <<role, term, votedFor, votes, msgs>>

HandleRV(n, m) ==
  /\ m.type = "RV" /\ m.from # n
  /\ LET higher == m.term > term[n]
         t2 == IF higher THEN m.term ELSE term[n]
         vf == IF higher THEN NONE ELSE votedFor[n]
         utd == m.llt > LastT(log[n]) \/ (m.llt = LastT(log[n]) /\ m.lli >= Len(log[n]))
         g == m.term = t2 /\ (vf = NONE \/ vf = m.from) /\ utd
     IN /\ term' = [term EXCEPT ![n] = t2]
        /\ role' = IF higher THEN [role EXCEPT ![n] = "Follower"] ELSE role
        /\ votes' = IF higher THEN [votes EXCEPT ![n] = {}] ELSE votes
        /\ votedFor' = [votedFor EXCEPT ![n] = IF g THEN m.from ELSE vf]
        /\ msgs' = msgs \cup {[type |-> "V", term |-> t2, from |-> n, to |-> m.from, granted |-> g]}
  /\ UNCHANGED log

HandleV(n, m) ==
  /\ m.type = "V" /\ m.to = n
  /\ LET higher == m.term > term[n]
         t2 == IF higher THEN m.term ELSE term[n]
         r1 == IF higher THEN "Follower" ELSE role[n]
         v1 == IF higher THEN {} ELSE votes[n]
         ok == r1 = "Candidate" /\ m.term = t2 /\ m.granted
         v2 == IF ok THEN v1 \cup {m.from} ELSE v1
         r2 == IF ok /\ 2 * Cardinality(v2) > 3 THEN "Leader" ELSE r1
     IN /\ term' = [term EXCEPT ![n] = t2]
        /\ role' = [role EXCEPT ![n] = r2]
        /\ votes' = [votes EXCEPT ![n] = v2]
        /\ votedFor' = IF higher THEN [votedFor EXCEPT ![n] = NONE] ELSE votedFor
  /\ UNCHANGED <<log, msgs>>

Next == \E n \in N : Timeout(n) \/ ClientAppend(n) \/ \E m \in msgs : HandleRV(n, m) \/ HandleV(n, m)
Spec == Init /\ [][Next]_vars

SentV(n, t, c) == \E m \in msgs : m.type = "V" /\ m.from = n /\ m.term = t /\ m.to = c /\ m.granted

ElectionSafety == \A a, b \in N : (a # b /\ role[a] = "Leader" /\ role[b] = "Leader") => term[a] # term[b]
OneVotePerTerm == \A n, c1, c2 \in N : \A t \in 0..2 :
   (SentV(n, t, c1) /\ SentV(n, t, c2)) => c1 = c2
VotesBacked == \A c, n \in N : (role[c] \in {"Candidate","Leader"} /\ n # c /\ n \in votes[c]) => SentV(n, term[c], c)
LeaderMajority == \A c \in N : role[c] = "Leader" => 2 * Cardinality(votes[c]) > 3
====
