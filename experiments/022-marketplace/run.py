"""Grade trusted, saved candidates against the frozen case list."""
import json
import sys
import traceback
from bench import workspace
from cases import CASES


def run(arm):
    results = {}
    for name, test in CASES.items():
        with workspace(arm) as lab:
            try:
                test(lab)
            except Exception as err:
                frames = traceback.extract_tb(err.__traceback__)
                results[name] = type(err).__name__ + " " + str(frames[-1].line)
            else:
                results[name] = "pass"
    return results


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    for arm in sys.argv[1:] or ["starter", "control", *"ABCDE"]:
        if arm != "starter":
            from bench import BASE
            assert (BASE / "submissions" / arm / "orders.py").exists(), arm
        results = run(arm)
        print(json.dumps({"arm": arm, "results": results}), flush=True)
        if arm == "control":
            assert set(results.values()) == {"pass"}
