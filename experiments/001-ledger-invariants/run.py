"""Synthetic ledger: replayable generated sequences against an independent oracle."""
import argparse
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Operation:
    kind: str
    key: int
    amount: int = 0


class Ledger:
    def __init__(self, faulty=False):
        self.balance = 0
        self.posted = {}
        self.reversed = set()
        self.faulty = faulty

    def apply(self, op):
        if op.kind == "post" and op.key not in self.posted:
            self.posted[op.key] = op.amount
            self.balance += op.amount
        elif op.kind == "reverse" and op.key in self.posted:
            if op.key not in self.reversed or self.faulty:
                self.balance -= self.posted[op.key]
                self.reversed.add(op.key)


def expected_balance(history):
    """Recompute from first accepted postings, excluding subsequently reversed keys."""
    first_posts = {}
    reversals = set()
    for i, op in enumerate(history):
        if op.kind == "post":
            first_posts.setdefault(op.key, (i, op.amount))
        elif op.key in first_posts and first_posts[op.key][0] < i:
            reversals.add(op.key)
    return sum(amount for key, (_, amount) in first_posts.items() if key not in reversals)


def check(operations, faulty=False):
    ledger = Ledger(faulty=faulty)
    for index, op in enumerate(operations):
        ledger.apply(op)
        expected = expected_balance(operations[: index + 1])
        if ledger.balance != expected:
            return {"step": index + 1, "actual": ledger.balance, "expected": expected,
                    "trace": operations[: index + 1]}
    return None


def generate(seed, steps):
    rng = random.Random(seed)
    return [Operation(rng.choice(("post", "reverse")), rng.randrange(5), rng.randint(1, 100))
            for _ in range(steps)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--cases", type=int, default=100)
    parser.add_argument("--steps", type=int, default=30)
    args = parser.parse_args()
    if args.cases <= 0 or args.steps <= 0:
        parser.error("cases and steps must be positive")
    first_fault = None
    for seed in range(args.seed, args.seed + args.cases):
        operations = generate(seed, args.steps)
        clean = check(operations)
        if clean:
            print(f"FAIL clean candidate: seed={seed}, {clean}")
            return 1
        if first_fault is None:
            failure = check(operations, faulty=True)
            if failure:
                first_fault = (seed, failure)
    print(f"PASS clean candidate: {args.cases} sequences of {args.steps} operations")
    if first_fault is None:
        print("INCONCLUSIVE: no generated sequence exposed the deliberate defect")
        return 1
    seed, failure = first_fault
    print(f"DETECTED deliberate duplicate-reversal defect: seed={seed}, step={failure['step']}")
    print(f"expected={failure['expected']} actual={failure['actual']}")
    for op in failure["trace"]:
        print(op)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
