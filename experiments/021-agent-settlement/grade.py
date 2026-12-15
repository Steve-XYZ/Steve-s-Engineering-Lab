"""Held-out reconciliation by folding accepted ledger entries after each action."""
from fractions import Fraction
from itertools import product
from random import Random

LIMITS = {"b": 20, "c": 10**32}
SEED = 21021


def histories():
    # Each tuple is (events, actions). Negative actions prepare (-1 = first).
    alphabet = list(product(("capture", "refund"), (1, 19, 20, 21)))
    for ops in product(alphabet, repeat=3):
        events = [("a", i, "p", *op) for i, op in enumerate(ops)]
        for order in [(0, 1, 2), (2, 1, 0)]:
            yield events, (-1, -2, -3, *order, order[0])
    for amount in (0, -1, 20, 21, 40, 59, 60, 1000, 1001, 40 * 10**28 + 20):
        for shop in "abc":
            events = [(shop, 0, "p", "capture", amount),
                      (shop, 1, "q", "capture", 20),
                      (shop, 2, "p", "refund", -1),
                      (shop, 3, "p", "void", 1),
                      (shop, 4, "p", "refund", amount + 1),
                      (shop, 5, "p", "refund", amount),
                      (shop, 6, "p", "capture", 1)]
            yield events, tuple(i for j in range(len(events)) for i in (-j-1, j))
    yield [("a", 1, "p", "refund", 1), ("a", 1, "q", "capture", 20),
           ("b", 1, "p", "capture", 20)], (-1, 0, -2, 1, -3, 2)
    rng = Random(SEED)
    for _ in range(500):
        events, actions = [], []
        for i in range(16):
            events.append((rng.choice("ab"), rng.randrange(8), rng.choice("pq"),
                           rng.choice(["capture", "capture", "refund", "refund", "other"]),
                           rng.choice([-1, 0, 1, 10, 19, 20, 21, 40, 60, 999, 1000, 1001])))
            actions.extend([-i-1, rng.randrange(i+1)])
        tail = list(range(16))
        rng.shuffle(tail)
        yield events, actions + tail


def grade(Book):
    failures = 0
    first = None
    for count, (events, actions) in enumerate(histories(), 1):
        limits = LIMITS.copy()
        b = Book(limits)
        entries, consumed, queue = {}, set(), {}
        for step, i in enumerate(actions):
            if i < 0:
                queue[-1-i] = b.prepare(events[-1-i])
                actual = expected = None
            else:
                s, d, p, kind, n = events[i]
                remaining = sum(entries.get((s, p), []))
                expected = False
                if (s, d) not in consumed and n > 0:
                    if kind == "capture" and (s, p) not in entries and n <= LIMITS.get(s, 1000):
                        entries[s, p] = [n]
                        expected = True
                    elif kind == "refund" and remaining >= n:
                        entries[s, p].append(-n)
                        expected = True
                consumed.add((s, d))
                actual = queue[i]()
            totals = {k: sum(v) for k, v in entries.items()}
            balances = {}
            for (s, _), gross in totals.items():
                fee = int(Fraction(gross, 40) + Fraction(1, 2))
                balances[s] = balances.get(s, 0) + gross - fee
            if (actual is not expected or limits != LIMITS or
                    (b.gross, b.balance, b.seen) != (totals, balances, consumed)):
                failures += 1
                first = first or [count, step + 1]
                break
    return {"cases": count, "failed": failures, "first_case_step": first}
