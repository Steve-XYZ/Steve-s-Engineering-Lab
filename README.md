# Steve's Engineering Lab

A personal laboratory for learning engineering techniques that let humans and coding agents build more ambitious, reliable software. The goal is to discover capabilities worth adopting in real projects, not collect tools or expand Steve's Agents with untested instructions.

## Start here

- [Research roadmap](ROADMAP.md): prioritized questions, techniques and candidate tools.
- [Experiment template](EXPERIMENT.md): the minimum record for a reproducible experiment.
- [001: Ledger invariants](experiments/001-ledger-invariants/README.md): a small, dependency-free starting experiment for generated operation sequences and replayable counterexamples.

Run the first experiment with Python 3.11 or later:

```sh
python3 experiments/001-ledger-invariants/run.py --seed 42 --cases 100 --steps 30
python3 -m unittest discover -s experiments/001-ledger-invariants -v
```

The first command runs a correct reference candidate and a deliberately faulty candidate against an independent ledger oracle. The faulty candidate should fail, with its seed and operation trace printed. The test command checks the runner and the illustrative defect. Neither command uses external services or model tokens.

## Working model

Each experiment starts with a concrete engineering question and a cheap baseline. Compare alternatives against the same contract and workload. Measure correctness, failure detection, resource use, and human intervention where relevant. Keep the reproduction, evidence, limitations and adoption decision. Do not turn a successful experiment into a global rule until it proves useful on a representative project.

The lab is separate from [Steve's Agents](https://github.com/Steve-XYZ/Steve-s-Agents). Findings can become project-owned tests, small tools, conditional skill references, or no change at all. Historical task replay belongs to the Engineering Time Machine; this lab tests new engineering techniques.

Use synthetic examples and personally owned code only. Never import employer repositories, data, credentials, internal tickets, or private traces. No paid API calls or production access by default.
