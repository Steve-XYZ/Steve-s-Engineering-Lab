"""Grade saved artifacts locally. No providers, accounts or network needed."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from faults import CONTROL, mutants
from grade import grade

ROOT = Path(__file__).resolve().parent


def score(code):
    scope = {}
    exec(compile(code, "settlement.py", "exec"), scope)
    return grade(scope["Book"])


def fails(code, suite):
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "settlement.py").write_text(code)
        Path(tmp, "test.py").write_text((ROOT / suite).read_text())
        result = subprocess.run([sys.executable, "-E", "-B", "test.py"], cwd=tmp,
                                capture_output=True, text=True, timeout=10)
        if result.returncode and ("AssertionError" not in result.stderr or
                                  "ERROR:" in result.stderr):
            raise RuntimeError(result.stderr)
        return bool(result.returncode)


def measure():
    sources = {"starter": (ROOT / "starter/settlement.py").read_text(), "clean": CONTROL}
    suites = {"smoke": "starter/smoke.py", "replay": "replay.py", "model": "model.py"}
    for arm in "ABCE":
        directory = ROOT / "submissions" / arm
        sources[arm] = (directory / "settlement.py").read_text()
        suites[arm] = directory / "checks.py"
        assert not fails(sources[arm], suites[arm])
        assert not fails(sources[arm], suites["smoke"])
        if arm in "CE":
            assert not fails(sources[arm], suites["replay"])
        if arm == "E":
            assert not fails(sources[arm], suites["model"])
    grades = {name: score(code) for name, code in sources.items()}
    assert grades["starter"]["failed"] and not grades["clean"]["failed"]
    killed = {name: [] for name in suites}
    for suite in suites.values():
        assert not fails(CONTROL, suite), suite
    witnesses = {}
    for name, code in mutants():
        witnesses[name] = score(code)["first_case_step"]
        assert witnesses[name], name
        for label, suite in suites.items():
            if fails(code, suite):
                killed[label].append(name)
    bundles = {}
    for arm, components in {"A": ["A"], "B": ["B"], "C": ["C", "replay"],
                            "D": ["B"], "E": ["E", "replay", "model"]}.items():
        found = set(killed["smoke"]).union(*(killed[x] for x in components))
        bundles[arm] = {"caught": len(found), "missed": sorted(set(witnesses) - found)}
    assert all(not fails(sources[x], "followup.py") for x in ["clean", *"ABCE"])
    recovered = [name for name, code in mutants() if fails(code, "followup.py")]
    for bundle in bundles.values():
        bundle["post_hoc_caught"] = len(witnesses) - len(set(bundle["missed"]) - set(recovered))
    return {"post_hoc": recovered, "grades": grades, "witnesses": witnesses, "detected": killed, "bundles": bundles}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    print(json.dumps(measure(), indent=2, sort_keys=True))
