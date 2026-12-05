# 013: Crash-resilient business workflows

Question: can persisted workflow state and provider idempotency prevent duplicate side effects across process crashes?

A synthetic job charges 37 minor units at a separate provider, stores its receipt, then marks the workflow done. Both local workflow state and provider state use independent SQLite files with transactions and synchronous FULL. The naive provider accepts every retry; the corrected provider enforces a unique operation key and returns the original receipt. Run each candidate in a subprocess and terminate with os._exit at seven named points before/after commits. Resume twice, verify final state and exact provider side effects. Include an uninterrupted control and three repeated crashes in the uncertain outcome window.

    python3 experiments/013-durable-workflow/run.py

Real processes and SQLite transactions are exercised; no real payment provider. This tests process interruption and retry semantics, not power loss, cross-machine consensus or Temporal itself. An idempotent provider or equivalent reconciliation protocol is required for the guarantee.
