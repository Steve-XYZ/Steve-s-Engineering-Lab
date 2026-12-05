# 003: Mutation feedback

Question: do boundary-oriented examples and generated properties improve test effectiveness on a fee quote function?

The contract accepts integer minor units from 1 through 1000, valid standard/premium tiers, and a nonnegative integer balance covering amount plus fee. Fee is 5% or 2% floored, capped at 10. Return null for invalid requests. Three test arms: ordinary examples; examples plus predeclared boundary cases; both plus fast-check (seed 42, 300 inputs). Use StrykerJS command runner on fee.mjs only, one worker. Stryker's automatic mutants are distinct from five hand-coded external faults used for a separate check. Compare killed, survived, no-coverage, timeout and errors, without counting tooling failures as kills.

Run after npm install:

    node experiments/003-mutation-feedback/run.mjs

This is a fixed comparison, not an agent improvement experiment: boundary cases were authored before observing Stryker output in this run. It does not prove that iterative mutation feedback improves agent reasoning. No paid models.
