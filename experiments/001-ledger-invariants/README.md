# 001: Ledger invariants

## Question

Can deterministic generated operation sequences expose an idempotency defect while leaving a clean candidate untouched?

## Contract

This is a toy ledger, not a production accounting implementation. Amounts are integer minor units. Posting a key once adds its amount; duplicate posts do nothing. Reversing a posted key subtracts its original amount once; reversing an unknown or previously reversed key does nothing. The balance equals the total of first accepted postings that have not been reversed.

The candidate updates an incremental balance. The independent check recomputes the balance from operation history after each step. The known faulty variant permits duplicate reversals. The explicit three-step example is the baseline; generated sequences explore more orders with a reproducible seed.

## Reproduce

From the repository root with Python 3.11+:

```sh
python3 -m unittest discover -s experiments/001-ledger-invariants -v
python3 experiments/001-ledger-invariants/run.py --seed 42 --cases 100 --steps 30
```

The runner reports the first failing prefix for the faulty variant. It does not automatically shrink or minimize that prefix. Replay with the reported seed and step count. No dependencies, real money, external systems or concurrency are involved.

## Limits and next step

This is a smoke test of the experiment pattern, not evidence that generated testing outperforms well-chosen examples: the explicit example also detects the fault. The next experiment should compare a frozen example suite against property-based generators on a blinded collection of faults, using a mature library with shrinking (such as fast-check or FsCheck). Measure false positives, fault detection, runtime and cost.

## Initial observed results

The starter was run locally using the commands above. All three unit tests passed. The clean candidate matched the oracle for 100 sequences of 30 operations. The faulty candidate diverged at seed 42, step 11 (expected 99 minor units, actual 34). No comparative detection-rate, elapsed-time or memory benchmark was conducted.
