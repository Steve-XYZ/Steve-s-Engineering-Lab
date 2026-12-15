"""Check test sensitivity on the same implementation, one change at a time."""
import json
import subprocess
import sys
from bench import BASE, workspace
from cases import CASES

# file, unique original, replacement, independent witness
FAULTS = {
    "gap": ("orders", 'data["rev"] <= row["rev"]', 'data["rev"] != row["rev"] + 1', "revision"),
    "repricing": ("orders", "item = {**row, **data}", 'item = {**row, **data, "bps": 0}', "snapshot"),
    "plan_overflow": ("orders", "<= 10000", "<= 10001", "plans"),
    "stale_wallet": ("wallet", "WHERE excluded.rev > current.rev", "", "replay"),
    "stale_report": ("reports", "WHERE excluded.rev > current.rev", "", "replay"),
    "wrong_day": ("reports", "AND day=?", "AND day<=?", "2201"),
    "tie": ("reports", "+ 5000", "+ 4999", "exact"),
    "float": ("wallet", '(n * r["bps"] + 5000) // 10000', 'int(n * r["bps"] / 10000 + 0.5)', "exact"),
    "waiver_order": ("wallet", 'ORDER BY "order"', 'ORDER BY "order" DESC', "promo"),
    "pool_scope": ("wallet", 'pools[day] = left - discount', 'pools[day] = left', "promo"),
    "denial": ("wallet", '    db.execute("INSERT INTO payments', '    if not ok: return False\n    db.execute("INSERT INTO payments', "sticky"),
    "payload": ("wallet", 'and prior["seller"] == seller', '', "conflict"),
    "legacy_debits": ("wallet", "AND ok=1", "", "legacy"),
    "negative": ("wallet", "return balance", "return max(0, balance)", "debt"),
    "drop_rejection": ("relay", "                return", "                continue", "transport"),
    "lost_ack": ("relay", '        emit("orders", "ack", id=item["id"])', '        pass', "crash_ack"),
}


def install(lab, name):
    file, old, new, _ = FAULTS[name]
    path = lab.path / (file + ".py")
    src = path.read_text()
    assert src.count(old) == 1
    path.write_text(src.replace(old, new))


def validate():
    for name, (_, _, _, case) in FAULTS.items():
        with workspace("control") as lab:
            install(lab, name)
            try:
                CASES[case](lab)
            except (AssertionError, subprocess.CalledProcessError):
                continue
            raise ValueError(name)


def probe(lab, checks):
    for tool in (BASE / "tools").glob("*.py"):
        (lab.path / tool.name).write_bytes(tool.read_bytes())
    (lab.path / "checks.py").write_bytes(checks.read_bytes())
    try:
        run = subprocess.run([sys.executable, "-EB", "checks.py"], cwd=lab.path,
                             capture_output=True, timeout=20)
    except subprocess.TimeoutExpired:
        return "timeout"
    if run.returncode == 0:
        return "pass"
    return "caught" if b"AssertionError" in run.stderr + run.stdout else "error"


def score(arm):
    checks = BASE / "submissions" / arm / "checks.py"
    with workspace("control") as lab:
        clean = probe(lab, checks)
        if clean != "pass":
            return {"clean": clean}
    result = {"clean": clean}
    for name in FAULTS:
        with workspace("control") as lab:
            install(lab, name)
            result[name] = probe(lab, checks)
    return result


if __name__ == "__main__":
    assert __debug__
    validate()
    for arm in sys.argv[1:]:
        print(json.dumps({"arm": arm, "results": score(arm)}), flush=True)
