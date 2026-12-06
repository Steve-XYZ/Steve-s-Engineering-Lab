# 021 How much engineering assurance earns a place in Steve's workflow?

**Proposed for round four. Investigate further.** Build on the integrated fulfillment system from experiment 020 and measure which checks improve a release decision, which evidence helps an agent finish a task, and what each improvement costs to set up and maintain.

Round three detected all seven injected faults with the combined suite and accepted all eight clean controls. Lean replay caught three, all shared with final-state SQL reconciliation. The smoke comparison was intentionally narrow, the same authors designed the faults and checks, and the study measured neither operator time nor agent performance. Use a stronger baseline, independent holdouts, and a separate workflow comparison. [Round-three results](../../RESULTS-ROUND3.md) · [Experiment 020](../020-integrated-fulfillment)

## Question and falsifiers

| Hypothesis | Observation that would change the decision |
| --- | --- |
| A history oracle can add practical coverage to final-state SQL and ordinary sequence assertions. | The conventional baseline catches every history-only holdout, or the oracle also rejects legal concurrent histories. |
| Recovery and compatibility rehearsals catch release failures that isolated fresh-run tests miss. | Prior and current versions behave identically under the frozen rollout and interruption cases, or a cheaper check detects the same violations. |
| Agents can use project-owned evidence to close more tasks with the same budget, or close the same tasks with less human effort. | Paired runs yield equivalent outcomes and costs, add unnecessary work to clean changes, or cause any missed invariant or unsupported readiness claim. |

## One system, two comparisons

Extend 020 as a disposable fulfillment service with PostgreSQL-backed inventory and carrier state, separate durable workflow storage, and two independently versioned consumers. Use the existing Lean, Temporal, Pact and Aspire work where it applies. Keep the baseline and candidates on the same service revisions, operations, failure schedules and host. The baseline includes business assertions, real PostgreSQL integration, sequence tests, enriched structured logs and ordinary release checks.

The first comparison measures which checks catch a fault, how early they catch it, and whether they reject a clean run. The second keeps Steve's Agents and the harness fixed while changing the project evidence available at the relevant workflow step. Measure setup and maintenance separately from the time and cost of using the evidence on a task. [Study protocol](PROTOCOL.md)

| Slice | Candidate and strongest cheaper comparison | Decision this can inform |
| --- | --- | --- |
| State and concurrency | Lean history replay and generated schedules alongside SQL constraints, table-driven history assertions and reconciliation. Try a bounded TLC model only if callback ordering or progress remains unclear. | Which invariants belong in types or transactions, which in repeatable tests, and which justify a model? |
| Persistence and recovery | Real PostgreSQL contention, response loss and process interruption with Temporal history replay and controlled schedules. Compare ordinary integration assertions and endpoint-level retry checks. | Which ambiguous outcomes or recovery guarantees need proof before release? |
| Compatibility and rollout | Pact verification across old and new consumers, persisted Temporal histories, and an expand, backfill, switch and rollback rehearsal. Compare ordinary schema and both-consumer integration checks. | Which release checks catch migration, API or workflow drift soon enough to stop a rollout? |
| Diagnosis | OpenTelemetry traces in Aspire alongside enriched structured logs and direct SQL. Give both views the same workload and correlation identifiers. | When does opening the dashboard reduce investigation time, and when are logs sufficient? |
| Performance and feedback cost | Measure the happy path and contention, then profile a seeded slowdown. Record recall from targeted mutation and generated histories alongside the suite's feedback time. Keep mutants exploratory and report only witnessed behavior differences as defects. | Which commands fit a worktree loop, a PR gate or an on-demand rehearsal? |
| Transfer | Recreate one narrow ledger invariant in synthetic .NET and one boundary or compatibility check in synthetic TypeScript. Use personally owned workflows as task shapes. | Which technique transfers to a .NET ledger or a COL V2-style slice without bringing the fulfillment stack along? |

## What comes out of the round

1. A frozen corpus and reproducible commands, with a conventional baseline strong enough to challenge the advanced checks.
2. A detection matrix with clean controls, uncertainty, cost, and the smallest retained counterexample for each claimed advantage.
3. Paired workflow receipts that show the actual fix, evidence used, review outcome, rework and human interventions.
4. A decision per technique: try one project-owned pilot, investigate a named gap, or reject the proposed use. Record the trigger, command, placement, cost ceiling, owner and removal condition for anything that earns a pilot.

## Reproduce

Use the existing [020 setup and runner](../020-integrated-fulfillment#reproduce) to establish the reference on a supported host. The PostgreSQL rehearsal, holdout corpus and workflow comparisons are planned. Freeze their exact setup, versions, commands, case manifests and budgets before crossover or unsealing the holdout. The protocol specifies the first implementation slice and the criteria for expanding it. [Study protocol](PROTOCOL.md)

## Results and decision

The round-four experiments are unrun. The inherited result is evidence for investigating further in the lab. Project pilots and changes to installed guidance each require their own evidence and decision.
