# Research roadmap

A backlog, not a commitment to adopt every tool. Start with the lowest-cost experiment that can settle the question.

| Track | Candidate techniques and tools | First question | Priority |
| --- | --- | --- | --- |
| Correctness | Property-based testing: FsCheck, fast-check | Can generated financial operations expose defects missed by examples? | Now |
| Correctness | Mutation testing: Stryker.NET, StrykerJS | Which realistic faults survive our tests? | Next |
| Architecture | Typed domain models, Effect, architecture fitness functions | Can types and dependency rules eliminate invalid states and boundaries? | Next |
| Integration | Testcontainers, Pact, oasdiff | Can we catch schema and contract drift before deployment? | Next |
| Observability | OpenTelemetry, Aspire Dashboard | Can correlated telemetry reduce investigation time? | Next |
| Performance | BenchmarkDotNet, k6, dotnet-trace, SQL plans | Can an agent isolate a bottleneck and prove a measurable improvement? | Next |
| Systems | Model-based testing, Coyote, deterministic scheduling | Can reproducible operation schedules expose concurrency faults? | Later |
| Formal methods | TLA+, Dafny, Lean 4 | Can a small model or proof find a defect that tests and review miss? | Later |
| Systems | Deterministic fault simulation, durable workflow semantics | Can a small system survive replay, interruption and partial failures? | Later |
| Security | Threat modeling, OWASP ASVS, negative authorization tests | Can boundary-specific tests catch access control and replay failures? | Later |
| Release | Migration rehearsals, rollback and recovery drills | Can we establish a safe rollout and verified recovery? | Later |
| Languages | Rust, F#, Zig; deeper TypeScript and SQL | Which language properties unlock a useful capability rather than novelty? | Research |

## Adoption rule

A technique earns adoption when it addresses a concrete failure, beats or complements a baseline, fits the project's resource budget, and has a reproducible command. Prefer an existing skill or project-owned tool to a new global workflow.
