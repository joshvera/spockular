---- MODULE Inbox ----
EXTENDS Naturals, Sequences, FiniteSets

RING == 3
AHEAD == 2
MAXMSG == 5
NONE == 99   \* stands for Option::None in the ring

VARIABLES nextId, unacked, handled, slot, effects, net

vars == <<nextId, unacked, handled, slot, effects, net>>

Ids == 0..(MAXMSG-1)

Min(S) == CHOOSE x \in S : \A y \in S : x <= y
LowWater == IF unacked = {} THEN nextId ELSE Min(unacked)

Init ==
  /\ nextId = 0
  /\ unacked = {}
  /\ handled = [i \in 0..(RING-1) |-> NONE]
  /\ slot = 0
  /\ effects = <<>>
  /\ net = {}          \* acks ever sent; delivery does not consume (duplication), drop = never delivered

Publish ==
  /\ nextId < MAXMSG
  /\ nextId < LowWater + AHEAD
  /\ unacked' = unacked \cup {nextId}
  /\ nextId' = nextId + 1
  /\ UNCHANGED <<handled, slot, effects, net>>

Seen(h, id) == \E i \in 0..(RING-2) : h[i] = id

\* Handle one id of a batch: returns [h, s, e]
Step(st, id) ==
  IF Seen(st.h, id) THEN st
  ELSE [h |-> [st.h EXCEPT ![st.s] = id],
        s |-> (st.s + 1) % RING,
        e |-> Append(st.e, id)]

Batches == {<<a>> : a \in unacked} \cup {p \in unacked \X unacked : p[1] # p[2]}

HandleBatch ==
  \E batch \in Batches :
    LET st0 == [h |-> handled, s |-> slot, e |-> effects]
        st1 == Step(st0, batch[1])
        st2 == IF Len(batch) = 2 THEN Step(st1, batch[2]) ELSE st1
    IN /\ handled' = st2.h
       /\ slot' = st2.s
       /\ effects' = st2.e
       /\ net' = net \cup {batch[i] : i \in 1..Len(batch)}
       /\ UNCHANGED <<nextId, unacked>>

OnAck ==
  \E id \in net :
    /\ unacked' = unacked \ {id}
    /\ UNCHANGED <<nextId, handled, slot, effects, net>>

Next == Publish \/ HandleBatch \/ OnAck

Spec == Init /\ [][Next]_vars

\* ---- Invariants ----
EffSet == {effects[i] : i \in 1..Len(effects)}

NoDuplicateEffects ==
  \A i, j \in 1..Len(effects) : i # j => effects[i] # effects[j]

AckedWereApplied ==
  \A id \in 0..(nextId-1) : id \notin unacked => id \in EffSet

RingIsRecent ==
  LET n == Len(effects)
      k == IF n < RING THEN n ELSE RING
  IN {handled[i] : i \in {j \in 0..(RING-1) : handled[j] # NONE}}
       = {effects[i] : i \in (n-k+1)..n}

PublishWindow ==
  /\ \A id \in unacked : id < nextId
  /\ nextId <= LowWater + AHEAD

TypeOK ==
  /\ nextId \in 0..MAXMSG
  /\ unacked \subseteq Ids
  /\ net \subseteq Ids
====
