"""Public example: apply snapshots out of order, then process pending work."""
from tempfile import TemporaryDirectory
from runtime import call, drain

with TemporaryDirectory() as root:
    k = dict(shop="s", order="10")
    assert call(root, "orders", "sale", **k, seller="m", day="x", gross=100)
    assert call(root, "orders", "plan", shop="s", bps=0)
    assert call(root, "orders", "correct", **k, rev=3, refunded=40)
    for message in reversed(call(root, "orders", "pending")):
        for name in ["wallet", "reports"]:
            assert call(root, name, "apply", message=message)
    assert call(root, "wallet", "balance", shop="s", seller="m") == 58
    drain(root)
    assert call(root, "reports", "daily", shop="s", day="x")["fee"] == 2
