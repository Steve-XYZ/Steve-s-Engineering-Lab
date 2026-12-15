import json
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import legacy
import relay
import runtime


def spend(root, i):
    return runtime.call(root, "wallet", "pay", shop="a", seller="s",
                        request=str(i), amount=60)


class Checks(unittest.TestCase):
    def setUp(self):
        self.root = self.enterContext(TemporaryDirectory(dir="."))
        self.key = dict(shop="a", order="2")

    def orders(self, action, **kw):
        return runtime.call(self.root, "orders", action, **kw)

    def sale(self, gross=100, seller="s", order="2", day="M", shop="a"):
        return self.orders("sale", shop=shop, order=order, seller=seller,
                           day=day, gross=gross)

    def correct(self, rev, refunded):
        return self.orders("correct", **self.key, rev=rev, refunded=refunded)

    def balance(self, seller="s", shop="a"):
        return runtime.call(self.root, "wallet", "balance", shop=shop, seller=seller)

    def pay(self, amount, request="p", seller="s", shop="a"):
        return runtime.call(self.root, "wallet", "pay", shop=shop,
                            seller=seller, amount=amount, request=request)

    def daily(self, day="M"):
        return runtime.call(self.root, "reports", "daily", shop="a", day=day)

    def test_snapshots(self):
        self.assertIsNone(self.orders("get", **self.key))
        self.assertFalse(self.correct(1, 0))
        self.assertFalse(self.sale(0))
        self.assertTrue(self.sale())
        self.assertTrue(self.orders("plan", shop="a", bps=10000))
        for rate in (-1, 10001):
            self.assertFalse(self.orders("plan", shop="a", bps=rate))
        self.assertFalse(self.correct(0, 10))
        self.assertFalse(self.correct(8, 101))
        self.assertFalse(self.correct(8, -1))
        self.assertTrue(self.correct(8, 100))
        self.assertFalse(self.sale())
        self.assertTrue(self.correct(9, 100))
        self.assertTrue(self.correct(12, 80))
        self.assertFalse(self.correct(12, 70))
        self.assertFalse(self.correct(11, 0))
        queue = self.orders("pending")
        self.assertEqual([m["rev"] for m in queue], [0, 8, 9, 12])
        self.assertEqual(queue[-1], dict(self.orders("get", **self.key), id=queue[-1]["id"]))
        self.assertEqual(queue[-1]["bps"], 250)
        for service in ("wallet", "reports"):
            for i in (2, 0, 3, 1, 3):
                self.assertTrue(runtime.call(self.root, service, "apply", message=queue[i]))
                if i == 2:
                    if service == "wallet":
                        self.assertEqual(self.balance(), 0)
                    else:
                        self.assertEqual(self.daily(), dict(orders=1, gross=0, fee=0, payable=0))
        runtime.drain(self.root)
        self.assertEqual(self.balance(), 19)
        self.assertEqual(self.daily(), dict(orders=1, gross=20, fee=1, payable=19))
        self.assertTrue(self.sale(order="new"))
        self.assertGreater(self.orders("pending")[0]["id"], queue[-1]["id"])
        runtime.drain(self.root)
        self.assertEqual(self.daily()["fee"], 101)

    def test_promotion(self):
        day = "promo:|☃"
        self.orders("plan", shop="a", bps=10000)
        self.sale(day=day)
        runtime.drain(self.root)
        self.assertTrue(self.pay(37))
        self.sale(25, "v", "10", day)
        self.sale(20, "v", "é", day)
        self.assertTrue(self.sale(20, "v", "other", day+"!"))
        runtime.drain(self.root)
        self.assertEqual(self.balance(), -25)
        self.assertEqual(self.balance("v"), 45)
        self.assertEqual(self.daily(day), dict(orders=3, gross=145, fee=108, payable=37))
        self.correct(5, 100)
        runtime.drain(self.root)
        self.assertEqual(self.balance("v"), 57)
        self.assertEqual(self.balance(), -37)

    def test_payments(self):
        self.assertFalse(self.pay(10))
        self.assertFalse(self.pay(0, "zero"))
        self.assertFalse(self.pay(-1, "neg"))
        self.sale()
        self.sale(shop="b")
        self.sale(seller="v", order="v")
        runtime.drain(self.root)
        self.assertFalse(self.pay(10))
        self.assertTrue(self.pay(10, shop="b"))
        self.assertTrue(self.pay(97, "ok"))
        self.assertFalse(self.pay(97, "ok", "v"))
        self.assertFalse(self.pay(96, "ok"))
        self.correct(2, 100)
        runtime.drain(self.root)
        self.assertTrue(self.pay(97, "ok"))
        self.assertEqual(self.balance(), -97)
        self.assertEqual(self.balance(shop="b"), 87)

    def test_large(self):
        maximum = 2**63 - 1
        self.orders("plan", shop="a", bps=0)
        for i in range(2):
            self.sale(maximum, order=str(i), day=str(i))
            runtime.drain(self.root)
            self.assertTrue(self.pay(maximum, str(i)))
        self.assertEqual(self.balance(), 0)
        self.orders("plan", shop="a", bps=9999)
        self.sale(maximum)
        runtime.drain(self.root)
        expected = (maximum + 4999) // 10000
        self.assertEqual(self.daily()["payable"], expected)
        self.assertEqual(self.balance(), expected)

    def test_workers(self):
        self.sale()
        runtime.drain(self.root)
        with ProcessPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(spend, [self.root]*8, range(8))), 1)
        self.assertEqual(self.balance(), 37)

    def test_crash(self):
        self.sale()
        for stage in ("wallet", "reports", "ack"):
            result = subprocess.run([sys.executable, "runtime.py", self.root, "relay"],
                                    input=json.dumps(["drain", {"stop": stage}]), text=True)
            self.assertEqual(result.returncode, 73)
            self.assertEqual(len(self.orders("pending")), int(stage != "ack"))
            self.assertEqual(self.balance(), 97)
            self.assertEqual(self.daily()["orders"], int(stage != "wallet"))
        runtime.drain(self.root)
        self.assertEqual(self.daily()["payable"], 97)

    def test_transport(self):
        self.sale()
        self.sale(order="second")
        stages = []

        def emit(service, action, **data):
            if service == "reports":
                return False
            return runtime.call(self.root, service, action, **data)

        relay.drain(self.root, emit, stages.append)
        self.assertEqual(stages, ["wallet"])
        self.assertEqual(len(self.orders("pending")), 2)
        with self.assertRaises(ConnectionError):
            relay.drain(self.root, lambda *args, **kw: self.fail_transport(), stages.append)
        runtime.drain(self.root)
        self.assertEqual(self.balance(), 194)

    @staticmethod
    def fail_transport():
        raise ConnectionError

    def test_legacy(self):
        item = dict(**self.key, seller="s", day="M", gross=100, bps=500,
                    rev=0, refunded=0)
        for name, ddl in legacy.SCHEMA.items():
            db = sqlite3.connect(Path(self.root, name+".db"))
            with db:
                db.executescript(ddl)
                db.execute("INSERT INTO current VALUES (?,?,?,?,?,?,?,?)",
                           tuple(item[k] for k in legacy.FIELDS))
                if name == "wallet":
                    db.executemany("INSERT INTO payments VALUES ('a',?,'s',20,?)",
                                   [("accepted", 1), ("rejected", 0)])
                if name == "orders":
                    db.execute("INSERT INTO queue(body) VALUES (?)",
                               (json.dumps(dict(item, order="old")),))
                    db.execute("INSERT INTO current SELECT shop,'old',seller,day,gross,bps,rev,refunded FROM current")
            db.close()
        self.assertEqual(len(self.orders("pending")), 1)
        self.assertEqual(self.balance(), 75)
        self.assertFalse(self.pay(20, "rejected"))
        self.assertTrue(self.pay(20, "accepted"))
        self.correct(7, 60)
        runtime.drain(self.root)
        self.assertEqual(self.balance(), 113)
        self.assertEqual(self.daily()["payable"], 133)


if __name__ == "__main__":
    unittest.main()
