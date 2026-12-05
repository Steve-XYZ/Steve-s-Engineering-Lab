# 019: Workflow evolution and replay compatibility

Question: can fresh workflow tests pass while a deployment breaks previously recorded histories?

An onboarding workflow waits for a review signal and executes an approval Activity. The old implementation emits one Activity command. An unsafe upgrade inserts a new Activity before the recorded Activity; fresh execution succeeds. The compatible upgrade uses Temporal's patched marker to insert the new Activity only on histories that can accept it. Record three old and three new histories using a real Temporal development server. Replay old histories with the unchanged, unsafe and patched definitions; replay new histories with the patched definition. Expect genuine NondeterminismError for the unsafe upgrade.

    python3 experiments/019-temporal-replay/run.py

Uses the same pinned Python SDK and local CLI as 015. This tests command history compatibility, not complete deployment safety or the semantics of every possible running history.
