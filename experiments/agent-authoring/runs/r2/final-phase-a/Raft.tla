---- MODULE Raft ----
EXTENDS Naturals, FiniteSets, Sequences

N == 3
Nodes == 0..(N-1)
MaxTerm == 2
MaxLog == 1

VARIABLES role, term, votedFor, votes, log, msgs
vars == <<role, term, votedFor, votes, log, msgs>>

None == N  \* not a node id

LastLogTerm(i) == IF Len(log[i]) = 0 THEN 0 ELSE log[i][Len(log[i])]

Init ==
  /\ role = [i \in Nodes |-> "Follower"]
  /\ term = [i \in Nodes |-> 0]
  /\ votedFor = [i \in Nodes |-> None]
  /\ votes = [i \in Nodes |-> {}]
  /\ log = [i \in Nodes |-> <<>>]
  /\ msgs = {}

\* timeout(): runtime only calls it when term < 2
Timeout(i) ==
  /\ term[i] < MaxTerm
  /\ role[i] # "Leader"
  /\ term' = [term EXCEPT ![i] = term[i] + 1]
  /\ role' = [role EXCEPT ![i] = "Candidate"]
  /\ votedFor' = [votedFor EXCEPT ![i] = i]
  /\ votes' = [votes EXCEPT ![i] = {i}]
  /\ msgs' = msgs \cup {[type |-> "RequestVote", term |-> term[i] + 1, from |-> i,
                         lastLogTerm |-> LastLogTerm(i), lastLogIndex |-> Len(log[i])]}
  /\ UNCHANGED log

\* client_append(): only called when log has fewer than 1 entry
ClientAppend(i) ==
  /\ Len(log[i]) < MaxLog
  /\ role[i] = "Leader"
  /\ log' = [log EXCEPT ![i] = Append(log[i], term[i])]
  /\ UNCHANGED <<role, term, votedFor, votes, msgs>>

HandleRequestVote(i, m) ==
  /\ m.type = "RequestVote"
  /\ m.from # i
  /\ LET t   == IF m.term > term[i] THEN m.term ELSE term[i]
         vf  == IF m.term > term[i] THEN None ELSE votedFor[i]
         r   == IF m.term > term[i] THEN "Follower" ELSE role[i]
         vs  == IF m.term > term[i] THEN {} ELSE votes[i]
         llt == LastLogTerm(i)
         utd == m.lastLogTerm > llt \/ (m.lastLogTerm = llt /\ m.lastLogIndex >= Len(log[i]))
         g   == m.term = t /\ (vf = None \/ vf = m.from) /\ utd
     IN /\ term' = [term EXCEPT ![i] = t]
        /\ role' = [role EXCEPT ![i] = r]
        /\ votes' = [votes EXCEPT ![i] = vs]
        /\ votedFor' = [votedFor EXCEPT ![i] = IF g THEN m.from ELSE vf]
        /\ msgs' = msgs \cup {[type |-> "Vote", term |-> t, from |-> i, to |-> m.from, granted |-> g]}
  /\ UNCHANGED log

HandleVote(i, m) ==
  /\ m.type = "Vote"
  /\ m.to = i
  /\ LET t  == IF m.term > term[i] THEN m.term ELSE term[i]
         vf == IF m.term > term[i] THEN None ELSE votedFor[i]
         r  == IF m.term > term[i] THEN "Follower" ELSE role[i]
         vs == IF m.term > term[i] THEN {} ELSE votes[i]
         acc == r = "Candidate" /\ m.term = t /\ m.granted
         vs2 == IF acc THEN vs \cup {m.from} ELSE vs
         r2  == IF acc /\ 2 * Cardinality(vs2) > N THEN "Leader" ELSE r
     IN /\ term' = [term EXCEPT ![i] = t]
        /\ votedFor' = [votedFor EXCEPT ![i] = vf]
        /\ votes' = [votes EXCEPT ![i] = vs2]
        /\ role' = [role EXCEPT ![i] = r2]
  /\ UNCHANGED <<log, msgs>>

\* Network: msgs is the set of every message ever sent; any can be delivered
\* any number of times (duplication), in any order, or never (drop).
Next ==
  \/ \E i \in Nodes : Timeout(i) \/ ClientAppend(i)
  \/ \E i \in Nodes, m \in msgs : HandleRequestVote(i, m) \/ HandleVote(i, m)

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ role \in [Nodes -> {"Follower", "Candidate", "Leader"}]
  /\ term \in [Nodes -> 0..MaxTerm]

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
====
