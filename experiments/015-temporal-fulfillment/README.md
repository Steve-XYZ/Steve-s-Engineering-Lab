# 015: Temporal fulfillment after a worker crash

A real local Temporal server runs an approval-gated reservation and shipping workflow. Activities use a separate SQLite database to represent an external inventory/shipping provider. The controller starts a real worker process, sends an approval signal, waits for the shipping transaction to commit, and kills that process before the Activity returns. A new worker on the same queue resumes from the existing Workflow ID. Compare a naive provider and a provider deduplicating shipping by order ID. Also exercise permanent shipping failure and compensation, and repeated worker loss.

The oracle reads SQLite directly, independently of the Workflow result. Inspect the final Temporal event history, replay it with the original workflow, and retain history JSON as evidence. A successful workflow with duplicate external effects is a failure of the naive arm.

Requires Temporal Python 1.9.0, Temporal CLI 1.3.0 and Python 3.11. Install requirements-round2.txt and point TEMPORAL_BIN at the CLI binary:

    python3 experiments/015-temporal-fulfillment/run.py

This tests real workflow/activity execution and worker failure, not Temporal server failure, production availability or exactly-once guarantees without idempotent effects.
