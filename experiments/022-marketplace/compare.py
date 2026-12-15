"""Paired exploratory reads on ordinary and shared-promotion business days."""
import json
import sqlite3
from statistics import median
from time import perf_counter_ns
from bench import workspace
from starter.legacy import SCHEMA


def measure(arm, interval):
    with workspace(arm) as lab:
        db = sqlite3.connect(lab.root / "wallet.db")
        expected = {str(k): 195000 for k in range(100)}
        def rows():
            pool = 37
            for i in range(50000):
                owner = str(i % 100)
                day = "regular"
                if interval and i % interval == 0:
                    day = "promo:m"
                    expected[owner] += min(10, pool)
                    pool = max(0, pool-10)
                yield ("s", f"{i:06d}", owner, day, 400, 250, 0, 0)
        with db:
            db.executescript(SCHEMA["wallet"])
            db.executemany("INSERT INTO current VALUES (?,?,?,?,?,?,?,?)", rows())
        db.close()
        times = []
        # Mix participants and non-participants on the 10% promotion day.
        for seller in ["0","0","1","10","2","20","3","30","4","40","5","50","6"]:
            start = perf_counter_ns()
            result = lab.bal(seller)
            times.append(round((perf_counter_ns() - start) / 1e6, 3))
            assert result == expected[seller], (seller, result, expected[seller])
        return dict(arm=arm, promo_pct=100//interval if interval else 0,
                    cold_ms=times[0], warm_ms=times[1:], median_ms=median(times[1:]))


if __name__ == "__main__":
    for interval in (0, 10, 1):
        for arm in ("E","indexed"):
            print(json.dumps(measure(arm, interval)), flush=True)
