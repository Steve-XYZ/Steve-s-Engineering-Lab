# 014: Inventory conservation over arbitrary histories (Lean)

Question: can we prove a reservation system never creates stock, including arbitrary mixtures of invalid requests, cancellation and shipping?

The warehouse tracks available, reserved and shipped units as natural numbers. Reserve, cancel and ship are guarded by available/reserved stock; insufficient requests are no-ops. Prove conservation after one step and any finite history, plus rejection behavior. Run the same proof against three independently injected implementation changes: cancel duplicates stock, shipping ignores its quantity, reservation subtracts without its guard. Confirm concrete counterexamples separately.

Run with Lean 4.19.0 on PATH:

    python3 experiments/014-lean-inventory/run.py

The proofs concern the functional model, not an actual warehouse database or concurrent transaction engine. The proof runner rejects admitted proofs and checks that deliberately broken versions fail at the named obligations, not at syntax.
