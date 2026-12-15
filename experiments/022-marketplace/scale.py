"""Exploratory after protocol freeze. Scores do not depend on timings."""
import json
from statistics import median
import sqlite3
import sys
from time import perf_counter_ns
from bench import workspace
from starter.legacy import SCHEMA


def sample(t, size):
    db = sqlite3.connect(t.root / "wallet.db")
    with db:
        db.executescript(SCHEMA["wallet"])
        db.executemany("INSERT INTO current VALUES (?,?,?,?,?,?,?,?)", (
            ("s", str(i), str(i % 100), "d", 400, 250, 0, 0) for i in range(size)))
    db.close()
    assert t.bal("0") == 390 * (size // 100)
    times = []
    for seller in range(1, 12):
        start = perf_counter_ns()
        result = t.bal(str(seller))
        times.append(round((perf_counter_ns() - start) / 1e6, 3))
        assert result == 390 * (size // 100)
    return dict(rows=size, ms=times, median_ms=median(times))


if __name__ == "__main__":
    for arm in sys.argv[1:] or "ABCDE":
        for size in (500, 50000):
            with workspace(arm) as lab:
                print(json.dumps({"arm": arm, **sample(lab, size)}), flush=True)
