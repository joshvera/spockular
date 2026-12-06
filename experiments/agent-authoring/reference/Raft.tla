---- MODULE Raft ----
EXTENDS Naturals, FiniteSets
CONSTANTS Nodes, MaxTerm, MaxLog, Buggy
VARIABLES role, term, votedFor, votes, log, msgs
vars == <<role, term, votedFor, votes, log, msgs>>
None == "none"
Len(s) == IF s = <<>> THEN 0 ELSE 1
LastTerm(n) == IF log[n] = <<>> THEN 0 ELSE log[n][Len(log[n])]
Init == /\ role = [n \in Nodes |-> "F"] /\ term = [n \in Nodes |-> 0]
        /\ votedFor = [n \in Nodes |-> None] /\ votes = [n \in Nodes |-> {}]
        /\ log = [n \in Nodes |-> <<>>] /\ msgs = {}
Timeout(n) == /\ role[n] # "L" /\ term[n] < MaxTerm
  /\ term' = [term EXCEPT ![n] = term[n]+1] /\ role' = [role EXCEPT ![n] = "C"]
  /\ votedFor' = [votedFor EXCEPT ![n] = n] /\ votes' = [votes EXCEPT ![n] = {n}]
  /\ msgs' = msgs \cup {[type |-> "RV", term |-> term[n]+1, from |-> n, lt |-> LastTerm(n), li |-> Len(log[n])]}
  /\ UNCHANGED log
Append(n) == /\ role[n] = "L" /\ Len(log[n]) < MaxLog
  /\ log' = [log EXCEPT ![n] = <<term[n]>>] /\ UNCHANGED <<role, term, votedFor, votes, msgs>>
\* observe term then act, expressed as intermediate values
RecvRV(n, m) == LET hi == m.term > term[n]
     t == IF hi THEN m.term ELSE term[n]
     r == IF hi THEN "F" ELSE role[n]
     vf == IF hi THEN None ELSE votedFor[n]
     vs == IF hi THEN {} ELSE votes[n]
     utd == m.lt > LastTerm(n) \/ (m.lt = LastTerm(n) /\ m.li >= Len(log[n]))
     g == m.term = t /\ (vf = None \/ vf = m.from) /\ utd
  IN /\ m.from # n
     /\ term' = [term EXCEPT ![n] = t] /\ role' = [role EXCEPT ![n] = r]
     /\ votedFor' = [votedFor EXCEPT ![n] = IF g THEN m.from ELSE vf]
     /\ votes' = [votes EXCEPT ![n] = vs]
     /\ msgs' = msgs \cup {[type |-> "V", term |-> t, from |-> n, to |-> m.from, granted |-> g]}
     /\ UNCHANGED log
RecvV(n, m) == LET hi == m.term > term[n]
     t == IF hi THEN m.term ELSE term[n]
     r == IF hi THEN "F" ELSE role[n]
     vf == IF hi THEN None ELSE votedFor[n]
     vs == IF hi THEN {} ELSE votes[n]
     count == r = "C" /\ (Buggy \/ m.term = t) /\ m.granted
     vs2 == IF count THEN vs \cup {m.from} ELSE vs
     r2 == IF count /\ 2 * Cardinality(vs2) > Cardinality(Nodes) THEN "L" ELSE r
  IN /\ m.to = n
     /\ term' = [term EXCEPT ![n] = t] /\ role' = [role EXCEPT ![n] = r2]
     /\ votedFor' = [votedFor EXCEPT ![n] = vf] /\ votes' = [votes EXCEPT ![n] = vs2]
     /\ UNCHANGED <<log, msgs>>
Next == \E n \in Nodes: Timeout(n) \/ Append(n) \/
          \E m \in msgs: (m.type = "RV" /\ RecvRV(n, m)) \/ (m.type = "V" /\ RecvV(n, m))
ElectionSafety == \A a, b \in Nodes: (a # b /\ role[a] = "L" /\ role[b] = "L") => term[a] # term[b]
OneVotePerTerm == \A m1, m2 \in msgs: (m1.type = "V" /\ m2.type = "V" /\ m1.granted /\ m2.granted /\ m1.from = m2.from /\ m1.term = m2.term) => m1.to = m2.to
VotesBacked == \A c \in Nodes: role[c] \in {"C","L"} => \A v \in votes[c] \ {c}: [type |-> "V", term |-> term[c], from |-> v, to |-> c, granted |-> TRUE] \in msgs
LeaderMajority == \A c \in Nodes: role[c] = "L" => 2 * Cardinality(votes[c]) > Cardinality(Nodes)
====
