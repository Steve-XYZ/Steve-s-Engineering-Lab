# 006: Diagnose failures through telemetry

Question: can correlated trace evidence distinguish failure origins that the current generic request log cannot?

Run 24 synthetic settlement requests concurrently (16 failures, eight clean). Four possible origins: authorization, wallet, database, provider. Both arms see the same workload. The baseline records request ID and success/failure only. The OpenTelemetry arm records nested component spans, explicit error status and parent IDs. The classifier uses the deepest error span, not injected ground truth; compare against the frozen failure plan after classification.

    python3 -m pip install -r requirements-lab.txt
    python3 experiments/006-observability/run.py

Uses the real OpenTelemetry Python SDK and in-memory exporter. No network collector, Aspire Dashboard or production instrumentation. This compares informational content, not logging versus tracing in general: enriched structured logs could carry similar evidence. Record span volume; no claims about human or model diagnosis speed.
