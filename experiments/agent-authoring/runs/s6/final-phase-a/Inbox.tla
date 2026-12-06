---- MODULE Inbox ----
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS RING, AHEAD, MAXMSG
None == 99

VARIABLES next_id, unacked, handled, slot, effects, acks
vars == <<next_id, unacked, handled, slot, effects, acks>>

Min(S) == CHOOSE x \in S : \A y \in S : x <= y
LowWater == IF unacked = {} THEN next_id ELSE Min(unacked)

Init == /\ next_id = 0
        /\ unacked = {}
        /\ handled = [i \in 0..RING-1 |-> None]
        /\ slot = 0
        /\ effects = <<>>
        /\ acks = {}   \* acks ever sent; network may deliver any of them any number of times, or never

Publish == /\ next_id < MAXMSG
           /\ ~(next_id >= LowWater + AHEAD)
           /\ unacked' = unacked \cup {next_id}
           /\ next_id' = next_id + 1
           /\ UNCHANGED <<handled, slot, effects, acks>>

Seen(h, id) == \E i \in 0..RING-1 : h[i] = id

\* process one id of a batch: state record -> state record
Step(st, id) ==
  IF Seen(st.h, id) THEN st
  ELSE [h |-> [st.h EXCEPT ![st.s] = id],
        s |-> (st.s + 1) % RING,
        e |-> Append(st.e, id)]

Batches == {<<a>> : a \in unacked} \cup
           {p \in unacked \X unacked : p[1] # p[2]}

HandleBatch ==
  \E batch \in Batches :
    LET st0 == [h |-> handled, s |-> slot, e |-> effects]
        st1 == Step(st0, batch[1])
        stF == IF Len(batch) = 2 THEN Step(st1, batch[2]) ELSE st1
    IN /\ handled' = stF.h
       /\ slot' = stF.s
       /\ effects' = stF.e
       /\ acks' = acks \cup {batch[i] : i \in 1..Len(batch)}
       /\ UNCHANGED <<next_id, unacked>>

OnAck == \E id \in acks :
           /\ unacked' = unacked \ {id}
           /\ UNCHANGED <<next_id, handled, slot, effects, acks>>

Next == Publish \/ HandleBatch \/ OnAck
Spec == Init /\ [][Next]_vars

EffSet == {effects[i] : i \in 1..Len(effects)}

NoDuplicateEffects ==
  \A i, j \in 1..Len(effects) : i # j => effects[i] # effects[j]

AckedWereApplied ==
  \A id \in 0..next_id-1 : id \notin unacked => id \in EffSet

RingIsRecent ==
  LET n == IF Len(effects) < RING THEN Len(effects) ELSE RING
  IN {handled[i] : i \in 0..RING-1} \ {None} =
     {effects[i] : i \in (Len(effects)-n+1)..Len(effects)}

PublishWindow ==
  /\ \A id \in unacked : id < next_id
  /\ next_id <= LowWater + AHEAD
====
