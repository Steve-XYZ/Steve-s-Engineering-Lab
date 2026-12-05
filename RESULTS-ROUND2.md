# Round two: advanced engineering experiments

**Six experiments completed; four required tool families executed; four research CI jobs passed.**

Tested code: [`9de7bca`](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/commit/9de7bca4987d45fdf3b61ad32fc9eba6914cf5e9). [Final research run 47538310189](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47538310189) completed successfully. Lean 4.19.0, Temporal Python 1.9.0 with CLI 1.3.0 local development server, Pact Python 3.2.0, and standalone Aspire Dashboard 13.6.5 all ran on hosted Linux runners. Aspire used Ubuntu 24.04 for the pinned Chromium/Playwright version. All fixtures and service data are synthetic. Round one remains unchanged.

## Results

| Experiment | Observed result | Meaning |
| --- | --- | --- |
| 014: Lean inventory | 5 clean theorems passed; 3 weakened implementations rejected and concrete counterexamples separately checked in Lean | Conservation holds for arbitrary finite histories of the specified guarded stock model |
| 015: Temporal fulfillment | 5 workflows completed; 4 real worker kills across three crash cases; 5 histories replayed | Recovery does not make external effects exactly-once; idempotency is necessary |
| 016: Pact evolution | 2 consumers, 6 providers, 4 interactions per provider; 7/12 compatibility checks pass as expected | Selective breaking changes are caught; contracts can miss repeated effects |
| 017: Aspire incidents | 6 scenarios, 3 real HTTP services, 18 spans, 18 correlated structured logs; both browser views rendered | Diagnose from actual dashboard evidence, distinguish failure, retry and lost context |
| 018: Lean authorization | 6 clean theorems verified; 2 weakened models rejected | A trusted tenant administrator cannot change another tenant; members cannot mutate state in this model |
| 019: Temporal replay | 3 fresh unsafe-upgrade runs pass, 3 old histories rejected on replay; compatible upgrade replays 3 old and 3 new histories | Fresh execution does not replace history compatibility verification |

Expected fault rejections are successful research outcomes, not a claim that all deliberately faulty implementations passed.

## 014 and 018: Proofs as a feedback mechanism

The real Lean checker verified 11 theorems over natural numbers, arbitrary initial states and finite request histories. The inventory model proves one-step and inductive conservation plus rejection of over-reservation, shipping and cancellation. The tenant model proves authorization frame properties and arbitrary-history isolation. Neither clean source contains admitted proofs. The recorded axiom reports use Lean's ordinary foundational axioms (propext and Quot.sound), not sorryAx.

Inventory negative controls change the implementation without changing the theorem. Duplicate cancellation creates stock; a lost shipping credit destroys stock; unguarded reservation permits creation through natural-number subtraction. The runner also compiles concrete decidable witnesses for each faulty implementation, so failure of a tactic alone is not the only evidence. The two authorization negative controls (cross-tenant administrator and member escalation) fail the unchanged proof obligations; concrete authorization witnesses were not separately compiled.

These are proofs of models, not proof that a TypeScript, SQL or C# service implements them. Natural numbers abstract away fixed-width overflow; the tenant model assumes a trusted principal and role, and does not model authentication or revocation of the actor's own privileges. Next: prove a refinement relation or differential-test an executable Lean reference model against a separately authored implementation, then add concurrency and persistent authorization state.

## 015: Real Temporal worker recovery

| Scenario | Worker processes killed | Shipments | Expected | Result |
| --- | ---: | ---: | ---: | --- |
| clean | 0 | 1 | 1 | shipped; safe |
| naive-crash | 1 | 2 | 1 | shipped; duplicate effect |
| safe-crash | 1 | 1 | 1 | shipped; safe |
| safe-repeat | 2 | 1 | 1 | shipped; safe |
| compensation | 0 | 0 | 0 | compensated; safe |

The experiment uses a separate SQLite provider, approval signal, reservation, shipping Activity and compensating release. The kill occurs after the provider commit but before the Activity returns. A new worker uses the same task queue and Workflow ID. The naive workflow completes successfully and ships twice. The safe workflow ships once even after repeated worker loss. A permanent shipping failure releases the reservation without shipping.

Independent database queries check the external effects; Temporal completion and replay are deliberately insufficient evidence. The repeated-crash case records Activity attempt 3; the permanent-failure history includes release instead of complete. All five histories replay against their original definition. This is real local Temporal server/worker execution, not a server-cluster restart or a proof of production availability. The external provider needs a stable operation key or reconciliation protocol. Next: server persistence, timeouts, signal races, non-idempotent compensation, and workflow version deployment.

## 016: Real Pact consumer/provider compatibility

| Provider | Legacy web | Mobile fulfillment | Repeated reservation |
| --- | --- | --- | --- |
| additive | Pass | Pass | 3 available; pass |
| remove-legacy | Reject | Pass | Not run |
| remove-mobile | Pass | Reject | Not run |
| unit-drift | Reject | Reject | Not run |
| tenant-leak | Pass | Reject | Not run |
| duplicate-effect | Pass | Pass | 1 available; fail |

Two actual consumers call Pact mock servers and produce two independent contracts. Provider verification replays four interactions per version, with provider-state setup resetting SQLite before each interaction. The expected compatibility matrix matched all twelve pairings: seven pass, five reject with response mismatches. The additive version satisfies both consumers. Removing one representation breaks only that consumer. Unit drift breaks both. Tenant leakage breaks the mobile contract.

The duplicate-effect provider passes both contracts, but a sequence test sees one unit remaining instead of three after two requests with the same idempotency key. The state reset between Pact interactions explains why the contracts do not prove this property. Keep sequence, persistence and negative security tests alongside consumer contracts. This is local consumer-driven verification, not a Pact Broker deployment matrix, cross-language consumer SDK evaluation or comprehensive authorization proof.

## 017: Real Aspire Dashboard

| Scenario | HTTP status | Connected spans | Diagnosis |
| --- | ---: | ---: | --- |
| clean | 200 | 3 | none |
| inventory-failed | 503 | 2 | inventory |
| carrier-failed | 503 | 3 | carrier |
| slow-carrier | 200 | 3 | slow-carrier |
| broken-context | 503 | 2 | incomplete |
| retry | 200 | 4 | recovered-carrier |

Three actual HTTP processes propagate W3C trace context and export OTLP traces and logs to an isolated standalone Aspire Dashboard container. The diagnostic program reads the dashboard's HTTP API rather than a local in-memory exporter. It verifies actual parent-child span relationships, root status, and trace/span correlation for every log. The broken-context case produces one detached span; the program reports incomplete evidence instead of inventing a cause. The recovered retry returns HTTP 200 while retaining the failed carrier attempt. The slow-carrier span was 163.072 ms in the downloaded final telemetry export, compared with 7.320 ms for the clean carrier request (one observation each, not a benchmark).

Playwright opens the dashboard's trace detail and structured logs pages, asserts the expected rendered data, and captures two screenshots. Both screenshots were inspected after downloading the final artifact. The trace screenshot shows all three services in one waterfall; the logs screenshot shows the failure, detached context and recovered retry with trace links. The raw export contains 18 spans and 18 structured logs.

The initial dashboard execution exposed string-encoded Boolean attributes: lab.local_error was exported as stringValue "true", not a native boolValue. The runner now explicitly decodes the observed representation and rejects unknown values. This illustrates why actual tool boundaries matter. The dashboard is unsecured only on loopback for synthetic local telemetry. Metrics views, persistence, retention, authentication and sustained load were not tested. Diagnosis uses intentional instrumentation, not a blind agent investigation or measured debugging-time comparison.

## 019: Replay-based workflow upgrade gates

The real Temporal server recorded three old, three unsafe-fresh and three compatible-fresh onboarding histories with review signals and Activity commands. The unsafe implementation inserts audit-review before record-decision. It runs correctly on fresh histories but the Replayer rejects every old history with a genuine nondeterminism error (activity type does not match the recorded command).

The compatible implementation uses workflow.patched("audit-review-v2"). It replays all three old histories and all three new histories. Inspection of generated histories confirms old runs contain record-decision alone; compatible fresh runs contain the core_patch marker followed by audit-review and record-decision. A fresh test is not a release gate for existing in-flight histories. Replay is also not proof of every business invariant; representative histories, retention and rollout policy remain necessary.

## Iterations and limitations

1. [Initial run 47537985166](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47537985166): inventory and both Temporal experiments passed. Tenant user-frame proof lacked a branch split; Pact verifier rejected the host mismatch; the pinned Playwright browser did not support Ubuntu 26.04. These were not counted as successful experiments.
2. [Second run 47538108225](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47538108225): corrected Lean and Pact passed; Temporal passed again. Browser installation on Ubuntu 24.04 and actual Aspire telemetry ingestion worked. Diagnosis failed because of the Boolean attribute representation. The downloaded JSON showed the string encoding.
3. [Final run 47538310189](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47538310189): all four jobs passed, including actual Aspire API and browser checks. The final code revision is pinned above.

Pinned direct dependencies and release versions are recorded in requirements-round2.txt and the workflow; the machine-readable job evidence also records available release hashes and the actual dashboard image digest. Python transitive packages and runner images are not immutable lockfiles. No tests ran on the user's Mac or ZBook. The experiment authors designed both contracts and faults; this is a controlled synthetic experiment, not an independent blind study. No measured agent productivity or token claims. No production access, employer data or paid model API calls.

## Evidence

- [Lean](results/2026-12-05-round2/lean.json)
- [Temporal](results/2026-12-05-round2/temporal.json)
- [Pact](results/2026-12-05-round2/pact.json)
- [Aspire](results/2026-12-05-round2/aspire.json)
- [Combined results](results/2026-12-05-round2/summary.json)

Raw artifacts (30-day retention): [Temporal histories](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47538310189/artifacts/15940317112), [Pact contracts and verifier matrix](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47538310189/artifacts/15940411807), [Aspire telemetry and browser screenshots](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47538310189/artifacts/15940800243). The committed JSON captures results, diagnostics and links after artifacts expire. Run the experiment commands from their README files to regenerate raw evidence.

## Proposed next research phase

Keep all four techniques in the lab. Build a single synthetic multi-tenant order fulfillment system with an executable reference model, an independently written implementation, Temporal orchestration, Pact consumers and Aspire telemetry. Inject faults at service boundaries, during schema evolution and at crash windows. Include faults that defeat one tool while another catches them. Compare detection, false positives, runtime and developer effort against a frozen conventional test suite, with separately authored holdout faults and repeated seeds.

Do not port the techniques into real projects yet. Our next decision is which combinations provide complementary evidence without excessive operational cost.
