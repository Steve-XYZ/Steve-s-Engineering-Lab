from tempfile import TemporaryDirectory
from runtime import call, drain

with TemporaryDirectory() as root:
    assert call(root, "orders", "sale", shop="a", order="1", seller="v", day="M", gross=400)
    drain(root)
    assert call(root, "wallet", "balance", shop="a", seller="v") == 390
    assert call(root, "reports", "daily", shop="a", day="M")["payable"] == 390
