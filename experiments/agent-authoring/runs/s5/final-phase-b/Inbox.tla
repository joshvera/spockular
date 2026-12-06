---- MODULE Inbox ----
EXTENDS Naturals, Sequences, FiniteSets

RING == 3
AHEAD == 2
MAXMSG == 5
None == 99   \* stands for Option::None in the ring

VARIABLES next_id, unacked, handled, slot, effects, sentAcks
vars == <<next_id, unacked, handled, slot, effects, sentAcks>>

Min(S) == CHOOSE x \in S : \A y \in S : x <= y
LowWater == IF unacked = {} THEN next_id ELSE Min(unacked)

Init ==
  /\ next_id = 0
  /\ unacked = {}
  /\ handled = [i \in 0..RING-1 |-> None]
  /\ slot = 0
  /\ effects = <<>>
  /\ sentAcks = {}

\* publish(): runtime only calls it while next_id < 5; it may return None (no change)
Publish ==
  /\ next_id < MAXMSG
  /\ next_id < LowWater + AHEAD
  /\ unacked' = unacked \cup {next_id}
  /\ next_id' = next_id + 1
  /\ UNCHANGED <<handled, slot, effects, sentAcks>>

Seen(h, id) == \E i \in 0..RING-2 : h[i] = id   \* code: for i in 0..RING - 1 (exclusive)

\* Process one id of a batch on a consumer state record
Step(st, id) ==
  IF Seen(st.h, id) THEN st
  ELSE [h |-> [st.h EXCEPT ![st.s] = id],
        s |-> (st.s + 1) % RING,
        e |-> Append(st.e, id)]

HandleBatch(batch) ==
  LET st0 == [h |-> handled, s |-> slot, e |-> effects]
      st1 == Step(st0, batch[1])
      stF == IF Len(batch) = 2 THEN Step(st1, batch[2]) ELSE st1
  IN /\ handled' = stF.h
     /\ slot' = stF.s
     /\ effects' = stF.e
     /\ sentAcks' = sentAcks \cup {batch[i] : i \in 1..Len(batch)}
     /\ UNCHANGED <<next_id, unacked>>

Batches == {<<a>> : a \in unacked} \cup ({<<a, b>> : a \in unacked, b \in unacked} \ {<<a, a>> : a \in unacked})

Deliver == \E b \in Batches : HandleBatch(b)

\* Network may delay/reorder/duplicate/drop acks: any ack ever sent may be delivered any number of times
OnAck == \E id \in sentAcks :
  /\ unacked' = unacked \ {id}
  /\ UNCHANGED <<next_id, handled, slot, effects, sentAcks>>

Next == Publish \/ Deliver \/ OnAck

Spec == Init /\ [][Next]_vars

EffectSet == {effects[i] : i \in 1..Len(effects)}

NoDuplicateEffects ==
  \A i, j \in 1..Len(effects) : i # j => effects[i] # effects[j]

AckedWereApplied ==
  \A id \in 0..next_id-1 : id \notin unacked => id \in EffectSet

MinN(a, b) == IF a < b THEN a ELSE b

RingIsRecent ==
  LET k == MinN(RING, Len(effects))
  IN {handled[i] : i \in 0..RING-1} \ {None}
       = {effects[i] : i \in (Len(effects)-k+1)..Len(effects)}

PublishWindow ==
  /\ \A id \in unacked : id < next_id
  /\ next_id <= LowWater + AHEAD
====
