----------------------------- MODULE Ledger -----------------------------
EXTENDS Naturals, FiniteSets
CONSTANTS Req, Broken
VARIABLES a, b, phase
vars == <<a, b, phase>>

Init == /\ a = 2
        /\ b = 0
        /\ phase = [r \in Req |-> "new"]

Reserve(r) == /\ phase[r] = "new"
              /\ a > 0
              /\ a' = a - 1
              /\ phase' = [phase EXCEPT ![r] = "reserved"]
              /\ UNCHANGED b

Settle(r) == /\ (phase[r] = "reserved" \/ (Broken /\ phase[r] = "settled"))
             /\ b' = b + 1
             /\ phase' = [phase EXCEPT ![r] = "settled"]
             /\ UNCHANGED a

Cancel(r) == /\ phase[r] = "reserved"
             /\ a' = a + 1
             /\ phase' = [phase EXCEPT ![r] = "cancelled"]
             /\ UNCHANGED b

Next == \E r \in Req: Reserve(r) \/ Settle(r) \/ Cancel(r)
Spec == Init /\ [][Next]_vars
TypeOK == /\ a \in Nat
          /\ b \in Nat
          /\ phase \in [Req -> {"new", "reserved", "settled", "cancelled"}]
Conservation == a + b + Cardinality({r \in Req: phase[r] = "reserved"}) = 2
=============================================================================
