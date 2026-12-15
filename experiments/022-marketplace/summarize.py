"""Summarize raw runs. Reject missing cases and incomplete trials."""
from collections import Counter
from pathlib import Path
import json
import sys

from cases import CASES
from mutations import FAULTS


def read(path):
    for row in path.read_text().splitlines():
        record = json.loads(row)
        yield record["arm"], record["results"]


def summary(folder):
    print("| Arm | Cases / 25, runs 1–3 | Caught / 16 | Survived | Unscored |")
    print("| --- | --- | --- | --- | --- |")
    for arm in ["starter", "control", *"ABCDE"]:
        counts = []
        failed = Counter()
        for i in (1, 2, 3):
            group = "controls" if len(arm) > 1 else arm
            rows = dict(read(folder / f"{group}-{i}.jsonl"))
            scores = rows[arm]
            assert scores.keys() == CASES.keys()
            counts.append(sum(x == "pass" for x in scores.values()))
            failed.update(name for name, value in scores.items() if value != "pass")
        if len(arm) > 1:
            caught = missed = missing = "n/a"
        else:
            scores = dict(read(folder / f"{arm}-mutations.jsonl"))[arm]
            assert scores.pop("clean") == "pass" and scores.keys() == FAULTS.keys()
            caught = sum(x == "caught" for x in scores.values())
            missed = ", ".join(k for k,v in scores.items() if v == "pass") or "none"
            missing = ", ".join(k for k,v in scores.items() if v not in ("caught","pass")) or "none"
        print(f"| {arm} | {', '.join(map(str, counts))} | {caught} | {missed} | {missing} |")
        if failed:
            print(arm, dict(failed), file=sys.stderr)


if __name__ == "__main__":
    summary(Path(sys.argv[1] if len(sys.argv) > 1 else "evidence"))
