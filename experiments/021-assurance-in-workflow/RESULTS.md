# Dispatch recovery results

The release check accepted all five controls and caught both injected faults. The stable-key crash run reused the carrier's original receipt and completed on dispatch attempt two. All seven Temporal histories replayed.

| Scenario | Workflow result | Carrier calls | Accepted shipments | Release check |
| --- | --- | ---: | ---: | --- |
| Clean order | Shipped | 1 | 1 | Pass |
| Worker killed after commit | Shipped | 2 | 1 | Pass |
| Unstable key after worker kill | Shipped | 2 | 2 | Duplicate shipment detected |
| Early dispatch | Shipped | 2 | 1 | Shipment before committed reservation detected |
| Missing dispatch intent | Blocked | 0 | 0 | Pass |
| Carrier outcome unknown to worker | Pending | 3 | 1 | Pass. Two units remained held. |
| Definitive carrier rejection | Released | 1 | 0 | Pass. All five units were available again. |

The controller read one committed shipment and a pending reservation through PostgreSQL before each of the two injected worker kills. It checked Temporal history after the kill and confirmed dispatch had yet to be acknowledged. The replacement worker used the same task queue. In the safe run, both carrier calls used `fulfillment:42` and the receipt stayed identical. The unstable-key variant changed the key with the attempt number and committed a second shipment. Temporal still reported `shipped` for both cases.

The early-dispatch case left the same inventory, reservation, intent, and shipment business data as the clean case. The carrier's independently read reservation state at the first commit exposed the ordering error. In the unknown-outcome case, PostgreSQL recorded an accepted receipt while the carrier returned HTTP 503 for every attempt. The workflow retained the hold for reconciliation.

The test supports keeping the durable intent, stable key, and independent sequence assertion in this fixture. Recovery timings describe one local run. The databases shared a PostgreSQL server, the carrier was a synthetic HTTP service, and the faults were visible calibration cases. Rollout behavior, service availability, independently authored holdouts, and agent workflow effects remain unmeasured.

The stable-key recovery took 16.2 seconds from worker termination to workflow completion. The unstable-key control completed in 16.1 seconds. The run used Linux x86-64, PostgreSQL 16.6, Temporal CLI 1.3.0, and Temporal SDK 1.9.0. [Tested commit](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/commit/8489ed95da84d8681d12b66cbcd7e518ca5997fd) · [Committed evidence](../../results/2026-12-06-round4/fulfillment-release-check.json)
