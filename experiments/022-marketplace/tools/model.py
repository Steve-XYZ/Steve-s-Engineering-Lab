"""Bounded check of latest-revision convergence and moving promo allowance."""
from itertools import permutations
from tempfile import TemporaryDirectory
from runtime import call

for order in permutations(range(3)):
    with TemporaryDirectory() as root:
        messages = [dict(shop="s", order=k, seller=k, day="promo:a", bps=10000,
                         gross=40, refunded=n, rev=v, id=i+1)
                    for i, (k, n, v) in enumerate([("b", 0, 0), ("a", 0, 0), ("a", 32, 1)])]
        seen = set()
        for i in order:
            seen.add(i)
            for svc in ["wallet", "reports"]:
                assert call(root, svc, "apply", message=messages[i])
            a = 8 if 2 in seen else (40 if 1 in seen else 0)
            b = 40 if 0 in seen else 0
            for seller, amount in [("a", min(a, 37)), ("b", min(b, max(0, 37-a)))]:
                assert call(root, "wallet", "balance", shop="s", seller=seller) == amount
            assert call(root, "reports", "daily", shop="s", day="promo:a")["payable"] == min(37, a+b)
