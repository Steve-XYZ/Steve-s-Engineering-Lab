# Working in the lab

- Start with the engineering question, baseline, invariant, falsifier and resource budget. Read `EXPERIMENT.md` only when adding or changing an experiment.
- Keep one directory per experiment. Use existing project tools and the cheapest reliable check. No shared framework until repeated experiments demonstrate a need.
- Compare the same requirement, workload and environment. Keep the oracle independent of the implementation. Use known faults and clean controls to check whether the method detects defects without rejecting valid behavior.
- Pin versions, seeds, commands and inputs. Retain minimal counterexamples and measured results. Record missing evidence, failed experiments and confounding factors. Never present a planned experiment as executed.
- Keep runtime, memory and agent usage proportionate. Prefer local execution and free tools; ask before spending money, using external services, or adding material dependencies.
- Use synthetic or personally owned material. No employer code, data, internal documents, credentials or private logs.
- Finish with a decision: adopt, investigate further, or reject, and explain the evidence. Do not change installed Steve's Agents guidance from this repository.
