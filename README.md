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
