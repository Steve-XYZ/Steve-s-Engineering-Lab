# Steve's Engineering Lab

A personal laboratory for learning techniques that let humans and coding agents build ambitious, reliable software. Discover capabilities worth adopting in real projects, not a collection of tools or new instructions.

## Research

- [Roadmap](ROADMAP.md): prioritized questions and candidates.
- [Experiment template](EXPERIMENT.md): the minimum reproducible record.
- [Results](RESULTS.md): measured outcomes, limitations and adoption decisions.

| Experiment | Question | Main tools |
| --- | --- | --- |
| [001](experiments/001-ledger-invariants) | Generated ledger histories smoke test | Python |
| [002](experiments/002-property-tests) | Properties vs examples on 24 witnessed faults | fast-check |
| [003](experiments/003-mutation-feedback) | Do boundary and property tests kill more mutants? | StrykerJS |
| [004](experiments/004-typed-domain) | Can types and runtime schemas rule out invalid states? | TypeScript, Effect |
| [005](experiments/005-architecture-fitness) | Can dependency rules catch architectural drift? | dependency-cruiser |
| [006](experiments/006-observability) | Can traces attribute a failed request? | OpenTelemetry |
| [007](experiments/007-performance) | Can measurement establish a faster algorithm? | BenchmarkDotNet, Python |
| [008](experiments/008-contract-verification) | Can contracts detect migration and API drift? | SQLite, PostgreSQL, Testcontainers, JSON Schema |
| [009](experiments/009-concurrency) | Can controlled schedules expose overspending? | Coyote, exhaustive small model |
| [010](experiments/010-state-model) | Can finite-state exploration find double settlement? | TLA+, TLC |
| [011](experiments/011-fault-simulation) | Can a model survive duplicated messages and faults? | Seeded simulator |
| [012](experiments/012-verified-allocation) | Can proofs catch out-of-bound defects? | Dafny |
| [013](experiments/013-durable-workflow) | Can a workflow survive real process crashes? | SQLite, subprocesses |

Every experiment has its own setup, run commands, acceptance condition and limitations. Install Node and Python dependencies only when needed. Run the numbered experiment from the root, or use the [research CI workflow](.github/workflows/research.yml). .NET, Java, Docker and Dafny are only needed for their own experiments.

The lab compares techniques against explicit contracts and frozen controls. A synthetic success is not production readiness; record unresolved issues. Do not adopt new global guidance without representative evidence.

The lab is independent of [Steve's Agents](https://github.com/Steve-XYZ/Steve-s-Agents). Findings can become project-owned tests, tools or conditional references. Historical task replay belongs in the Engineering Time Machine. Use synthetic or personally owned material only: no employer code, data, credentials, private traces, paid API calls or production access by default.

## Advanced research: round two

Six experiments extend the first research wave to real formal proofs, durable workflows, independently evolving consumers and cross-process diagnostics.

| Experiment | Question | Required tools |
| --- | --- | --- |
| [014](experiments/014-lean-inventory) | Does stock conservation hold for arbitrary reservation, cancellation and shipping histories? | Lean 4 |
| [015](experiments/015-temporal-fulfillment) | Can a real workflow recover a killed worker without repeating external effects? | Temporal |
| [016](experiments/016-pact-api-evolution) | Which provider versions can serve two independently evolving consumers? | Pact |
| [017](experiments/017-aspire-distributed-incidents) | Can actual dashboard telemetry attribute distributed failures, retries and missing context? | Aspire Dashboard, OpenTelemetry, Playwright |
| [018](experiments/018-lean-tenant-isolation) | Can a trusted-principal grant API preserve isolation for arbitrary histories? | Lean 4 |
| [019](experiments/019-temporal-replay) | Can fresh tests pass while an upgrade breaks recorded workflow histories? | Temporal |

See [round-two results](RESULTS-ROUND2.md) and the [advanced research workflow](.github/workflows/advanced-research.yml). Each experiment requires its named tool; missing tooling is a failed or unexecuted arm, never a substitute pass. No rollout to real projects is implied.

## Integrated research: round three

[020: Integrated multi-tenant fulfillment](experiments/020-integrated-fulfillment) combines Lean, Temporal, Pact, real SQLite-backed HTTP services, OpenTelemetry and Aspire in one system. Compare the same scenarios with smoke checks, consumer contracts, model replay, independent reconciliation and telemetry. See [round-three results](RESULTS-ROUND3.md) and the [integrated research workflow](.github/workflows/integrated-research.yml).

## Agent benchmarks

[021: Settlement callback repairs](experiments/021-agent-settlement) compares four coding sessions and a second-model review. Replay the submissions locally against an independent ledger oracle and 20 single-fault variants.

[022: Marketplace upgrade](experiments/022-marketplace) adds three persistent stores, crash recovery, competing workers, corrections and a shared fee waiver. Compare five submissions, 16 witnessed mutations and a 50,000-order wallet read experiment.
