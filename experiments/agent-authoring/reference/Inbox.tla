---- MODULE Inbox ----
EXTENDS Integers, Sequences, FiniteSets
CONSTANTS Ring, Ahead, MaxMsgs, SeenTo
VARIABLES nextId, unacked, handled, slot, effects, acks
Low == IF unacked = {} THEN nextId ELSE CHOOSE m \in unacked: \A u \in unacked: m <= u
Init == nextId = 0 /\ unacked = {} /\ handled = [i \in 0..Ring-1 |-> -1] /\ slot = 0 /\ effects = <<>> /\ acks = {}
Publish == nextId < MaxMsgs /\ nextId < Low + Ahead /\ nextId' = nextId + 1 /\ unacked' = unacked \cup {nextId}
   /\ UNCHANGED <<handled, slot, effects, acks>>
Seen(h, id) == \E i \in 0..SeenTo-1: h[i] = id
Step(st, id) == IF Seen(st.h, id) THEN st
   ELSE [h |-> [st.h EXCEPT ![st.s] = id], s |-> (st.s + 1) % Ring, e |-> Append(st.e, id)]
Batch(b) == LET s0 == [h |-> handled, s |-> slot, e |-> effects]
                s1 == Step(s0, b[1])
                s2 == IF Len(b) = 2 THEN Step(s1, b[2]) ELSE s1
   IN handled' = s2.h /\ slot' = s2.s /\ effects' = s2.e /\ acks' = acks \cup {b[i] : i \in 1..Len(b)}
      /\ UNCHANGED <<nextId, unacked>>
Deliver == \E x \in unacked: Batch(<<x>>) \/ \E y \in unacked \ {x}: Batch(<<x, y>>)
Ack == \E a \in acks: unacked' = unacked \ {a} /\ UNCHANGED <<nextId, handled, slot, effects, acks>>
Next == Publish \/ Deliver \/ Ack
NoDup == \A i, j \in 1..Len(effects): i # j => effects[i] # effects[j]
Acked == {i \in 0..nextId-1 : i \notin unacked}
AckedWereApplied == \A i \in Acked: \E k \in 1..Len(effects): effects[k] = i
RingIsRecent == LET n == IF Len(effects) < Ring THEN Len(effects) ELSE Ring
  IN {handled[i] : i \in 0..Ring-1} \ {-1} = {effects[k] : k \in (Len(effects)-n+1)..Len(effects)}
PublishWindow == (\A u \in unacked: u < nextId) /\ nextId <= Low + Ahead
====
