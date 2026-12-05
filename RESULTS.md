# Research results: 2026-12-05

**Twelve experiments completed, 17 measured arms, five successful research CI jobs.**

Tested revision: [`967740f`](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/commit/967740f13175bbf982d2945c92c701d1eabeff0d). [Research CI run 47534884485](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47534884485) completed successfully on Ubuntu GitHub-hosted runners. The existing experiment 001 checks also passed ([run 47534884463](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47534884463)). Results below are from the corrected research run, not hypothetical outcomes.

## Results and decisions

| Experiment | Baseline | Alternative | Decision |
| --- | --- | --- | --- |
| 002: Property testing | 11/24 (45.8%) witnessed defects detected by 10 examples | 24/24 (100.0%) with generated histories; clean control passed | Pilot in COL V2 and financial .NET code |
| 003: Mutation feedback | 34/43 (79.1%) generated mutants killed; 0/5 external faults | Boundary tests 41/43 (95.3%) and 5/5 external faults; properties add no kills | Pilot focused mutation runs, prioritize boundary tests |
| 004: Typed domain | Loose type accepts six invalid static constructions; runtime guard rejects 3/12 invalid fixtures | Compiler rejects all six; Effect rejects 12/12; 3/3 valid accepted | Apply to new domain states and external boundaries |
| 005: Architecture fitness | Syntax checks detect 0/5 structural faults | dependency-cruiser rejects 5/5; clean graph passes | Pilot project-specific dependency rules |
| 006: Observability | Root-only logs attribute 0/16 failure origins | OTel traces attribute 16/16; eight clean requests correctly classified | Pilot correlated traces in local services |
| 007: Performance | Repeated scan mean 488.23 µs | One-pass index mean 5.63 µs; 86.7x faster on this workload | Adopt measurement workflow, not blanket optimization |
| 008: Contracts | HTTP status smoke test detects 1/7 faults on SQLite, 1/7 on PostgreSQL | Contract plus semantic/old-query checks detect 7/7 on each; both valid controls pass | Pilot migration and API contract gates |
| 009: Concurrency | Sequential example passes; stale-check model fails 4/6 schedules | Corrected model fails 0/6; Coyote detects real C# overspend, none in corrected 200-attempt bound | Pilot on critical concurrent operations |
| 010: Model checking | Happy path misses duplicate settlement | TLC checks 16 correct-model states and detects violated conservation in faulty model | Investigate on stateful protocols |
| 011: Fault simulation | 198/200 seeded plans fail | 0/200 fail with deduplication; all complete after faults cease | Build a larger deterministic simulator |
| 012: Formal allocation | All 1616 bounded splitter cases pass even with a range-dependent defect | Dafny verifies two correct methods; rejects two faulty postconditions | Pilot proof for narrow critical functions |
| 013: Durable execution | 3/9 plans duplicate a provider side effect despite workflow completion | 0/9 fail with persisted idempotency keys; all complete | Adopt crash/retry testing and durable idempotency patterns |

## What we learned

- **Property testing earns a pilot, not a universal mandate.** Experiment 002 used four fixed seeds (up to 2,000 generated histories per fault), a history-based oracle and shrinking with replay. It detected 13 more deliberately injected ledger faults than the ten examples. The same author wrote the suites and faults; no blinded test-author study or matched execution budget was performed.
- **Mutation testing exposes gaps in the tests, not just the implementation.** Boundary cases raised the Stryker count from 34/43 to 41/43 and detected all five separate hand-coded faults. Adding 300 generated inputs did not increase detection. The two surviving mutations affect a redundant negative/zero-balance check; because accepted amounts are positive and final total must fit the balance, these may be equivalent. We did not prove equivalence with an independent exhaustive oracle. Do not chase 100% mutation scores indiscriminately. The five external faults were predeclared by the same author, not a blind holdout.
- **Types and runtime checks complement each other.** TypeScript negative fixtures use expect-error checks with strict and exact optional property settings. The Effect decoder rejects extra keys and empty/missing fields, but casts, unchecked external data and incorrect schemas can still bypass a guarantee.
- **Architecture rules are mechanical gates.** The initial run [47534685919](https://github.com/Steve-XYZ/Steve-s-Engineering-Lab/actions/runs/47534685919) found violations in JSON but failed because JSON report status was incorrectly treated as a gate. The correction keeps the JSON evidence, separately runs the error reporter and verifies its exit code against actual error counts. All five faulty graphs and the clean control pass the revised experiment. Static import graphs do not establish runtime boundaries.
- **Trace attribution is useful when the relevant evidence exists.** 96 spans versus 24 root records identify all 16 injected failure origins. This is not a comparison with enriched structured logs, nor a measurement of human diagnosis time. Aspire Dashboard was not run.
- **Performance claims need a named workload.** 10,000 events, 128 accounts, identical totals checked against an arithmetic oracle. BenchmarkDotNet ShortRun measured 488.23 µs versus 5.63 µs, about 86.7x, with similar allocation (537 B versus 536 B). The first run was about 110.9x on another hosted runner. Python's separate comparison measured 15.112 ms versus 0.307 ms (49.3x). Short-run microbenchmarks and shared runners do not establish production latency or Mac/WSL performance.
- **HTTP 200 is weak evidence.** Testcontainers ran real PostgreSQL 16.6 and SQLite ran in memory. The schema, semantic and old-consumer checks cover the same seven deliberate drifts and preserve additive compatibility. Pact and production migration rehearsal remain untested.
- **Concurrency is an independent correctness dimension.** Coyote rewrote and exercised the actual C# async program. The unsafe result was balance -4 with two accepted withdrawals of 7 from 10; the corrected lock-based implementation produced no detected violation within its 200-attempt limit. The separate six-schedule model is exhaustive only for that model.
- **Model checking finds a protocol flaw before implementation.** TLC 1.7.4 explored 16 distinct reachable states in the correct bounded model. The Python traversal produced the shortest violating history: reserve(1), settle(1), settle(1). A specification is not proof that a production implementation refines it; no liveness proof was attempted.
- **Simulations expose recovery invariants.** The seeded model checks after every step, then drains all pending work. Seed 0 first violates safety at step 65, and ends with total 22 instead of 15 in the unsafe arm. The same seed replays the violation. This is a small in-memory model, not a real network or TigerBeetle simulator.
- **Formal proofs cover mathematical domains beyond chosen examples.** At total 1001 and count 2, the faulty splitter returns 500 and zero extras, losing one unit. Dafny 4.9.1 accepts the two correct methods and reports two actual postcondition failures in the faulty methods. The verified contracts cover compressed allocation and per-index shares over mathematical integers, not fixed-width overflow, full accounting logic or refinement to existing code. Lean was not tested.
- **Workflow completion does not prove exactly-once effects.** A separate SQLite provider and local state DB run in real subprocesses with intentional exit at seven commit boundaries. In the baseline, interruption after the provider commit or before local receipt commit charges 74 instead of 37; three repeated crashes yield 148. Idempotency prevents duplicate provider records in all nine plans. This does not test power loss, distributed database consensus or Temporal itself.

## Evidence and reproduction

The machine-readable job records include all 17 RESULT payloads, available EVIDENCE payloads (generated counterexamples, mutation details, trace diagnoses and recovery plans), and selected tool diagnostics extracted from the successful run. The source code is pinned at the revision above.

- [JavaScript](results/2026-12-05/javascript.json)
- [Portable Python](results/2026-12-05/portable.json)
- [.NET](results/2026-12-05/dotnet.json)
- [PostgreSQL](results/2026-12-05/postgres.json)
- [Formal verification](results/2026-12-05/formal.json)

See the experiment README files for exact commands and dependency versions. Direct dependencies are pinned; the full npm dependency lockfile is retained in the CI JavaScript artifact (14-day retention), not checked in. Runner images, package transitives and Docker image tags are not immutable content-addressed inputs. Raw job logs and CI artifacts can expire. The committed JSON results preserve the observed measurements.

## Adoption order

1. Pilot stateful property tests and targeted mutation tests on one personally owned ledger, then compare against conventional tests with independent fault authorship and equivalent budgets.
2. Pilot discriminated domain states, runtime schemas and project-owned architecture checks in COL V2.
3. Prototype API/migration contracts against a disposable PostgreSQL database, and local correlated OpenTelemetry traces.
4. Pilot concurrency schedules and process-crash recovery on a personally owned synthetic financial subsystem.
5. Extend the state model and Dafny allocation proof to one representative protocol before considering a conditional reference in Steve's Agents.

These are **adoption candidates**, not production prescriptions. No employer code, data or production systems were used; no paid model API calls were made. No agent token usage, human intervention or real-project escaped-defect rates were measured. The experiments establish useful feedback mechanisms on synthetic fixtures, not measured improvements to an agent workflow. No change to Steve's Agents is justified solely by this run.
