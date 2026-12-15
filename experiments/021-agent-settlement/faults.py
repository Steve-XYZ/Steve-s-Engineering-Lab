"""Single faults in a common control so all submitted suites face identical code."""
from pathlib import Path

CONTROL = Path(__file__).with_name("control.py").read_text()
EDITS = {
    "stale": ("old = self.gross.get(key)", "old = snapshot"),
    "early_write": ("snapshot =", "self.balance.setdefault(shop, 0)\n        snapshot ="),
    "global_id": ("if token in self.seen:", "if any(d == delivery for _, d in self.seen):"),
    "retry_rejection": ("self.seen.add(token)", "if kind != 'refund' or old is not None: self.seen.add(token)"),
    "reopen": ("old is None", "not old"),
    "replace": ("old is None", "True"),
    "exclusive": ("cents <= self.limits", "cents < self.limits"),
    "default_cap": ("shop, 1000", "shop, 1001"),
    "ignore_config": ("self.limits.get(shop, 1000)", "1000"),
    "zero_capture": ("cents <= 0", "cents < 0 or (not cents and kind != 'capture')"),
    "negative_refund": ("cents <= 0", "cents <= 0 and not (kind == 'refund' and cents < 0)"),
    "unknown_kind": ('kind == "refund"', 'kind != "capture"'),
    "over_refund": ("cents <= old", "cents <= old + 1"),
    "reject_close": ("cents <= old", "cents < old"),
    "half_down": ("n + 20", "n + 19"),
    "float_fee": ("(n + 20) // 40", "int(n / 40 + 0.5)"),
    "delta_fee": ("net(new) - net(old or 0)", "net(new - (old or 0))"),
    "forget_other": ("self.balance.get(shop, 0)", "net(old or 0)"),
    "aggregate_fee": ("self.balance.get(shop, 0) + net(new) - net(old or 0)",
                      "net(sum(v for (s, _), v in self.gross.items() if s == shop))"),
    "lose_zero": ("return True", "if not self.balance[shop]: del self.balance[shop]\n            return True"),
}


def mutants():
    for name, (old, new) in EDITS.items():
        assert CONTROL.count(old) == 1, name
        yield name, CONTROL.replace(old, new)
