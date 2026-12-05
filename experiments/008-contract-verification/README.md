# 008: API and database contract verification

Question: can a consumer contract plus migration checks detect compatibility failures that a successful migration and HTTP 200 do not?

One existing account stores 1250 USD minor units. The new schema adds a currency column, preserving the old consumer query and balance. A real HTTP endpoint on a temporary loopback port reads the migrated database. Compare a status-only smoke test with JSON Schema, exact consumer semantics and an old-query compatibility check. Two clean cases include an additive optional field. Seven faults cover changed monetary values, currency drift, removed columns, missing/renamed fields, wrong types and invalid values.

    python3 -m pip install -r requirements-lab.txt
    python3 experiments/008-contract-verification/run.py --db sqlite
    python3 experiments/008-contract-verification/run.py --db postgres

The PostgreSQL arm uses Testcontainers and an isolated postgres:16.6-alpine container; requires Docker. SQLite is a cheap first seam, not evidence of PostgreSQL behavior. This is consumer-style schema and semantics checking, not a Pact broker or provider-state implementation. Pact remains a separate adoption question. No production data or endpoints.
