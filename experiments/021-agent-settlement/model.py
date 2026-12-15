"""Bounded refinement check: one payment, two IDs, limit 20, depth three."""
from itertools import product
from settlement import Book


def check():
    alphabet = list(product("ab", ("capture", "refund"), (1, 19, 20, 21)))
    for trace in product(alphabet, repeat=3):
        b = Book({"s": 20})
        queue = [b.prepare(("s", d, "p", op, amount)) for d, op, amount in trace]
        remaining, consumed = None, set()
        for (d, op, amount), run in zip(trace, queue):
            old = remaining
            if d not in consumed:
                if op == "capture" and old is None and amount <= 20:
                    remaining = amount
                if op == "refund" and old is not None and amount <= old:
                    remaining -= amount
            consumed.add(d)
            assert run() is (old != remaining), trace
            assert b.seen == {("s", i) for i in consumed}, trace
            expected = {} if remaining is None else {"s": min(19, remaining)}
            assert b.balance == expected, trace
            assert b.gross == ({} if remaining is None else {("s", "p"): remaining}), trace


if __name__ == "__main__":
    check()
