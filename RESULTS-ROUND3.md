# Round three: integrated engineering system

**15 scenarios completed; all 7 deliberate fault scenarios detected by the combined checks; all 8 clean/recovery controls accepted.**

Tested code: [`1424111`](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/commit/1424111050c4ddb90f5c5d7d71657cdf64da4843). [Integrated CI run 47547227949](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47547227949) passed on Ubuntu 24.04. The initial integrated execution passed without a repair iteration. Actual Lean 4.19.0, Temporal CLI 1.3.0 / SDK 1.9.0, Pact Python 3.2.0, separate SQLite-backed HTTP services and Aspire Dashboard 13.6.5 ran together. The dashboard image digest and proof diagnostics are retained in the result JSON.

## Detection matrix

The smoke arm checks portal HTTP availability and the expected terminal workflow outcome. Every row passed that deliberately narrow baseline. "Detect" below means a check rejected the injected fault; it is an expected successful research result. All 17 histories replayed, including the faulty ones.

| Scenario | Workflow outcome | Pact | Lean replay | SQL reconciliation | Trace continuity |
| --- | --- | --- | --- | --- | --- |
| clean | shipped | pass | pass | pass | pass |
| contention | insufficient, shipped, shipped | pass | pass | pass | pass |
| declined | declined | pass | pass | pass | pass |
| reject-carrier | compensated | pass | pass | pass | pass |
| carrier-retry | shipped | pass | pass | pass | pass |
| reserve-retry | shipped | pass | pass | pass | pass |
| worker-crash | shipped | pass | pass | pass | pass |
| server-restart | shipped | pass | pass | pass | pass |
| duplicate-reserve | shipped | pass | detect | detect | pass |
| duplicate-carrier | shipped | pass | pass | detect | pass |
| wrong-units | shipped | detect | pass | pass | pass |
| tenant-leak | shipped | detect | pass | pass | pass |
| lost-ship | shipped | pass | detect | detect | pass |
| detached | shipped | pass | pass | pass | detect |
| compound | shipped | pass | detect | detect | detect |

| Check | Fault scenarios detected | Clean controls falsely rejected |
| --- | ---: | ---: |
| Smoke | 0/7 | 0/8 |
| pact | 2/7 | 0/8 |
| lean | 3/7 | 0/8 |
| reconciliation | 4/7 | 0/8 |
| telemetry | 2/7 | 0/8 |
| Combined | 7/7 | 0/8 |

These are counts of deliberately selected scenarios, not independent defect rates. A stronger conventional test suite could check the same business invariants; the comparison is not evidence that these tools beat all conventional tests.

### Marginal contribution

Remove one check from the combined result (computed from the recorded detection matrix, not a rerun):

| Removed check | Fault scenarios still detected | Missed |
| --- | ---: | --- |
| pact | 5/7 | wrong-units, tenant-leak |
| lean | 7/7 | None |
| reconciliation | 6/7 | duplicate-carrier |
| telemetry | 6/7 | detached |

Pact, reconciliation and trace continuity cover all seven scenarios without Lean replay on this fixture. Lean detects three faults, all also detected by the handwritten reconciliation rules. This is an important negative finding about incremental coverage, not a reason to discard the formal model. The Lean proof establishes properties for arbitrary histories of the specified model, whereas reconciliation checks particular final-state invariants. The next experiment should seek a history-dependent defect with a valid-looking final snapshot that only model replay catches. We did not measure comparative implementation effort or execution cost.

## Concrete evidence

The downloaded artifact passed ZIP integrity verification. It contains 174 files, including 17 complete Temporal histories, two consumer contracts, the pre-restart history, per-scenario SQL snapshots, journals, Lean outputs, dashboard JSON and a rendered trace screenshot. The following details were independently inspected from those artifacts.

### State conformance and reconciliation

Initial tenant 0 stock is 5. A valid order for 2 ends with available 3, held 0, shipped 2. All values are units; the vector below is (available, held, shipped).

| Scenario | Actual stock | Lean expectation | Carrier records |
| --- | --- | --- | --- |
| Clean | (3,0,2) | (3,0,2) | 1 |
| Duplicate reservation | (1,2,2) | (3,0,2) | 1 |
| Lost shipping update | (3,2,0) | (3,0,2) | 1 |
| Duplicate carrier effect | (3,0,2) | (3,0,2) | 2 |
| Compound | (1,2,2) | (3,0,2) | 2 |

Every faulty workflow reported shipped. Conservation alone is insufficient: both the duplicate-reservation and lost-shipping vectors still sum to 5. Lean replay compares the actual request history with expected stock and order rows; reconciliation checks the stock aggregate against orders and compares external shipments with terminal orders. Only reconciliation detects the duplicate carrier shipment, which is outside the Lean model.

The compound scenario combines a response loss after reservation commit, a worker kill after carrier commit and missing trace propagation. It leaves two units held without a held order, commits two shipments for one order and emits two detached carrier spans. All four Pact interactions still pass; the three other checks identify their respective failures.

### Recovery and contention

- Concurrent requests: two orders for 4 units compete for tenant 0's 5 units; exactly one succeeds. A separate 6-unit order in tenant 1 succeeds, even with the same order ID. Final stock is (1,0,4) and (1,0,6); both models agree. This is one real contention execution, not exhaustive scheduling coverage.
- Approval declined: no order, shipment or journal row. Permanent rejection: the reservation is released; stock returns to 5 and no shipment exists.
- Transient carrier error and lost reservation response: the retry runs with no duplicated external effect in the corrected controls.
- Three real worker kills: one clean recovery and two fault scenarios (duplicate carrier and compound). The clean worker history records dispatch attempt 2; the carrier has exactly one committed shipment. In the compound history both reservation and dispatch reach attempt 2.
- One actual Temporal development-server process kill and restart, using the same persistent SQLite server database. Four events existed before termination; after restart the history prefix and run ID are checked. The signal arrives after restart and the final history contains 27 events. The original workflow completes. This demonstrates persistence across a local server process restart while awaiting approval, not a server crash mid-activity or multi-node availability.

### Pact and telemetry

Two real consumer contracts were verified against the inventory provider in all 15 scenarios: 30 consumer/provider pairings, 27 passed, three expected rejections (both consumers reject wrong units; only the worker contract rejects the tenant leak). The worker contract includes a specific unknown-tenant read; this does not prove comprehensive authorization.

Aspire returned 53 workflow HTTP spans and 53 correlated log records. The expected clean trace includes a controller root, inventory reserve, carrier dispatch and inventory ship. The rendered screenshot was inspected: all four spans appear in the waterfall. The detached scenario has one missing-parent span; the compound scenario has two. Normal retry and rejection errors are retained as evidence without falsely treating a recovered workflow as broken. These trace checks measure continuity of intentionally instrumented calls, not general automated incident diagnosis. The controller creates the trace and the worker forwards its context, rather than a full Temporal tracing integration.

## Decisions

1. Keep all research in the lab. The combined checks work on this shared system, but there is not yet a case for adopting every dependency in a production service.
2. Extend the fault corpus with independent authorship and a stronger conventional baseline. Compare both detection and cost; repeat the same workloads with different schedules.
3. Seek a history-dependent fault that escapes final-state reconciliation to establish Lean replay's additional practical value. Add independently captured requests to test journal completeness.
4. Move persistence to PostgreSQL and test transaction isolation, a server interruption during in-flight activities, ambiguous outcomes and bounded recovery. Exercise rolling provider/workflow versions instead of only isolated variants.
5. After the system has a representative fault corpus, evaluate agent diagnosis, fix success, token use, elapsed time and human intervention with and without these tools.

## Limits and reproducibility

All faults and controls were authored together and their expected outcomes declared before execution. This is not a blinded study. The transient post-commit error is injected only on workflow calls, so the Pact baseline remains a single interaction, not an assertion about the retry sequence. The model proves abstract natural-number invariants, not a universal implementation refinement theorem; it relies on a complete serialized operation journal. SQLite databases and a single-node development server do not establish PostgreSQL or distributed production guarantees. The smoke baseline is intentionally weak. The tested result does not measure hardware costs on the Mac or ZBook, agent productivity, or production escaped defects. Effect, TLA+, Stryker and Coyote were not executed in this pass. No production access, paid model API calls or employer material.

The evidence-only commit does not change executable code. The workflow and per-experiment README contain the commands and version pins. Full transitive dependencies and hosted runner images are not immutable lockfiles.

- [Committed result matrix, diagnostics and ablation](results/2026-12-05-round3/summary.json)
- [Raw CI artifact: journals, histories, SQL snapshots, Pact results, telemetry and screenshot](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47547227949/artifacts/15943832133) (30-day retention)
- [Integrated experiment](experiments/020-integrated-fulfillment)
