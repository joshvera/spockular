---- MODULE Raft ----
EXTENDS Naturals, Sequences, FiniteSets
N == {0,1,2}
NONE == 3
VARIABLES role, term, votedFor, votes, log, msgs
vars == <<role, term, votedFor, votes, log, msgs>>

LLT(n) == IF log[n] = <<>> THEN 0 ELSE log[n][Len(log[n])]

Init == /\ role = [n \in N |-> "F"]
        /\ term = [n \in N |-> 0]
        /\ votedFor = [n \in N |-> NONE]
        /\ votes = [n \in N |-> {}]
        /\ log = [n \in N |-> <<>>]
        /\ msgs = {}

Timeout(n) ==
  /\ term[n] < 2
  /\ role[n] # "L"
  /\ role' = [role EXCEPT ![n] = "C"]
  /\ term' = [term EXCEPT ![n] = @ + 1]
  /\ votedFor' = [votedFor EXCEPT ![n] = n]
  /\ votes' = [votes EXCEPT ![n] = {n}]
  /\ msgs' = msgs \cup {[type |-> "RV", term |-> term[n] + 1, from |-> n,
                         llt |-> LLT(n), lli |-> Len(log[n])]}
  /\ UNCHANGED log

ClientAppend(n) ==
  /\ role[n] = "L"
  /\ Len(log[n]) < 1
  /\ log' = [log EXCEPT ![n] = Append(@, term[n])]
  /\ UNCHANGED <<role, term, votedFor, votes, msgs>>

HandleRV(n, m) ==
  /\ m.type = "RV" /\ m.from # n
  /\ LET newer == m.term > term[n]
         t == IF newer THEN m.term ELSE term[n]
         vf == IF newer THEN NONE ELSE votedFor[n]
         utd == m.llt > LLT(n) \/ (m.llt = LLT(n) /\ m.lli >= Len(log[n]))
         g == m.term = t /\ (vf = NONE \/ vf = m.from) /\ utd
     IN /\ term' = [term EXCEPT ![n] = t]
        /\ role' = IF newer THEN [role EXCEPT ![n] = "F"] ELSE role
        /\ votes' = IF newer THEN [votes EXCEPT ![n] = {}] ELSE votes
        /\ votedFor' = [votedFor EXCEPT ![n] = IF g THEN m.from ELSE vf]
        /\ msgs' = msgs \cup {[type |-> "V", term |-> t, from |-> n, to |-> m.from, granted |-> g]}
  /\ UNCHANGED log

HandleV(n, m) ==
  /\ m.type = "V" /\ m.to = n
  /\ LET newer == m.term > term[n]
         t == IF newer THEN m.term ELSE term[n]
         r1 == IF newer THEN "F" ELSE role[n]
         v1 == IF newer THEN {} ELSE votes[n]
         win == r1 = "C" /\ m.term = t /\ m.granted
         v2 == IF win THEN v1 \cup {m.from} ELSE v1
         r2 == IF win /\ 2 * Cardinality(v2) > 3 THEN "L" ELSE r1
     IN /\ term' = [term EXCEPT ![n] = t]
        /\ role' = [role EXCEPT ![n] = r2]
        /\ votes' = [votes EXCEPT ![n] = v2]
  /\ UNCHANGED <<votedFor, log, msgs>>

Next == \/ \E n \in N : Timeout(n) \/ ClientAppend(n)
        \/ \E n \in N, m \in msgs : HandleRV(n, m) \/ HandleV(n, m)

Spec == Init /\ [][Next]_vars

ElectionSafety == \A a, b \in N : (a # b /\ role[a] = "L" /\ role[b] = "L") => term[a] # term[b]
Grants == {m \in msgs : m.type = "V" /\ m.granted}
OneVotePerTerm == \A m1, m2 \in Grants :
   (m1.from = m2.from /\ m1.term = m2.term) => m1.to = m2.to
VotesBacked == \A c \in N : role[c] \in {"C","L"} =>
   \A n \in votes[c] : n # c => \E m \in Grants :
      m.from = n /\ m.to = c /\ m.term = term[c]
LeaderMajority == \A c \in N : role[c] = "L" => 2 * Cardinality(votes[c]) > 3
====
