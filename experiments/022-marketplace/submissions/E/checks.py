import json
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import relay
from legacy import SCHEMA
from runtime import call, drain


class Settlement(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name

    def orders(self, action, **args):
        return call(self.root, "orders", action, shop="s", **args)

    def sale(self, order="1", seller="m", gross=100, day="d"):
        return self.orders("sale", order=order, seller=seller, day=day, gross=gross)

    def pending(self):
        return call(self.root, "orders", "pending")

    def balance(self, seller="m"):
        return call(self.root, "wallet", "balance", shop="s", seller=seller)

    def pay(self, request, amount, seller="m"):
        return call(self.root, "wallet", "pay", shop="s", seller=seller,
                    request=request, amount=amount)

    def daily(self, day="d"):
        return call(self.root, "reports", "daily", shop="s", day=day)

    def test_revisions(self):
        self.assertIsNone(self.orders("get", order="1"))
        self.assertEqual(self.balance(), 0)
        self.assertEqual(self.daily(), dict(orders=0, gross=0, fee=0, payable=0))
        self.assertFalse(self.orders("correct", order="1", rev=1, refunded=0))
        for bps in (-1, 10001):
            self.assertFalse(self.orders("plan", bps=bps))
        for gross in (-1, 0):
            self.assertFalse(self.sale(gross=gross))
        self.assertTrue(self.sale())
        self.assertTrue(self.orders("plan", bps=0))
        for rev, amount, ok in [(0, 0, False), (4, -1, False), (4, 101, False),
                                (4, 100, True), (4, 0, False), (3, 1, False),
                                (7, 40, True), (9, 40, True)]:
            self.assertIs(self.orders("correct", order="1", rev=rev, refunded=amount), ok)
            self.assertFalse(self.sale())
        self.assertEqual([m["rev"] for m in self.pending()], [0, 4, 7, 9])
        latest = self.orders("get", order="1")
        self.assertEqual(latest, dict(shop="s", seller="m", order="1", day="d",
                                     gross=100, bps=250, refunded=40, rev=9))
        for message in reversed(self.pending()):
            for service in ("reports", "wallet"):
                self.assertTrue(call(self.root, service, "apply", message=message))
                self.assertEqual(self.balance() if service == "wallet" else
                                 self.daily()["payable"], 58)
        drain(self.root)
        self.assertEqual(self.daily(), dict(orders=1, gross=60, fee=2, payable=58))
        self.assertTrue(self.orders("correct", order="1", rev=10, refunded=100))
        drain(self.root)
        self.assertEqual(self.daily(), dict(orders=1, gross=0, fee=0, payable=0))

    def test_promo(self):
        self.orders("plan", bps=10000)
        day = "promo:é"
        self.sale("2", "b", 40, day)
        drain(self.root)
        self.assertTrue(self.pay("p", 37, "b"))
        self.sale("10", "a", 40, day)
        self.sale("0", "a", 20, "promo:x")
        drain(self.root)
        self.assertEqual(self.balance("b"), -37)
        self.assertEqual(self.balance("a"), 57)
        self.assertEqual(self.daily(day), dict(orders=2, gross=80, fee=43, payable=37))
        self.orders("correct", order="10", rev=1, refunded=32)
        drain(self.root)
        self.assertEqual(self.balance("b"), -8)
        self.assertEqual(self.balance("a"), 28)
        self.assertEqual(self.daily(day)["fee"], 11)

    def test_payments(self):
        self.assertFalse(self.pay("no", 5))
        self.assertFalse(self.pay("invalid", 0))
        self.assertFalse(self.pay("negative", -1))
        self.sale()
        self.sale("2", "b")
        drain(self.root)
        self.assertFalse(self.pay("no", 5))
        self.assertFalse(self.pay("no", 1, "b"))
        self.assertTrue(self.pay("ok", 97))
        self.assertTrue(self.pay("ok", 97))
        self.assertFalse(self.pay("ok", 97, "b"))
        self.assertFalse(self.pay("ok", 96))
        self.assertEqual(self.balance(), 0)
        self.assertEqual(self.daily()["payable"], 194)

    def test_v1(self):
        item = dict(shop="s", order="old", seller="m", day="d", gross=100,
                    bps=500, rev=0, refunded=0)
        for name, schema in SCHEMA.items():
            db = sqlite3.connect(Path(self.root) / (name + ".db"))
            with db:
                db.executescript(schema)
                db.execute("INSERT INTO current VALUES (?,?,?,?,?,?,?,?)", tuple(item.values()))
                if name == "wallet":
                    db.executemany("INSERT INTO payments VALUES ('s',?,'m',?,?)",
                                   [("ok", 80, 1), ("no", 10, 0)])
            db.close()
        self.assertEqual(self.pending(), [])
        self.assertEqual(self.balance(), 15)
        self.assertTrue(self.pay("ok", 80))
        self.assertFalse(self.pay("no", 10))
        self.assertEqual(self.daily()["fee"], 5)
        self.orders("correct", order="old", rev=1, refunded=50)
        drain(self.root)
        self.assertEqual(self.balance(), -33)
        self.assertEqual(self.daily()["fee"], 3)

    def test_pending_v1_and_shop_isolation(self):
        item = dict(shop="s", order="é|'", seller="m", day="d", gross=20,
                    bps=250, rev=0, refunded=0)
        db = sqlite3.connect(Path(self.root) / "orders.db")
        with db:
            db.executescript(SCHEMA["orders"])
            db.execute("INSERT INTO current VALUES (?,?,?,?,?,?,?,?)", tuple(item.values()))
            db.execute("INSERT INTO queue VALUES (42,?)", (json.dumps(item),))
        db.close()
        self.assertEqual(self.pending(), [dict(item, id=42)])
        self.assertTrue(call(self.root, "orders", "sale", shop="s|", order=item["order"],
                             seller="m", day="d", gross=100))
        drain(self.root)
        self.assertTrue(call(self.root, "orders", "ack", id=42))
        self.assertEqual(self.daily()["payable"], 19)
        self.assertTrue(self.pay("p", 3))
        self.assertFalse(self.pay("p", 2))
        self.assertTrue(call(self.root, "wallet", "pay", shop="s|", seller="m",
                             request="p", amount=97))
        self.assertEqual(self.balance(), 16)

    def test_restart(self):
        for i, stage in enumerate(["wallet", "reports", "ack"], 1):
            self.sale(str(i))
            self.assertEqual(self.pending()[0]["id"], i)
            result = subprocess.run([sys.executable, "runtime.py", self.root, "relay"],
                                    input=json.dumps(["drain", {"stop": stage}]), text=True)
            self.assertEqual(result.returncode, 73)
            self.assertEqual(self.balance(), i * 97)
            self.assertEqual(self.daily()["orders"], i - (stage == "wallet"))
            self.assertEqual(len(self.pending()), int(stage != "ack"))
            drain(self.root)
            self.assertEqual(self.pending(), [])
            self.assertEqual(self.daily()["payable"], i * 97)

    def test_transport(self):
        self.sale()
        self.sale("2")
        stages = []

        def emit(service, action, **payload):
            if service == "reports":
                return False
            return call(self.root, service, action, **payload)

        relay.drain(self.root, emit, stages.append)
        self.assertEqual(stages, ["wallet"])
        self.assertEqual(len(self.pending()), 2)

        def lose_reply(service, action, **payload):
            result = call(self.root, service, action, **payload)
            if service == "reports":
                raise ConnectionError
            return result

        with self.assertRaises(ConnectionError):
            relay.drain(self.root, lose_reply, stages.append)
        self.assertEqual(len(self.pending()), 2)
        drain(self.root)
        self.assertEqual(self.balance(), 194)
        self.assertEqual(self.daily()["payable"], 194)

    def test_large_amounts(self):
        n = 2**63 - 1
        self.orders("plan", bps=5000)
        self.sale(gross=n)
        drain(self.root)
        self.assertEqual(self.daily()["fee"], 2**62)
        self.assertEqual(self.balance(), 2**62 - 1)
        self.orders("plan", bps=0)
        for i in range(2):
            self.sale(str(i + 2), gross=2**62, day=str(i))
            drain(self.root)
            self.assertTrue(self.pay(str(i), 2**62))
        self.assertEqual(self.balance(), 2**62 - 1)

    def test_concurrent(self):
        with ProcessPoolExecutor(4) as pool:
            sales = [pool.submit(call, self.root, "orders", "sale", shop="s", order="1",
                                 seller="m", day="d", gross=100) for _ in range(12)]
            self.assertEqual(sum(f.result() for f in sales), 1)
            self.assertEqual(len(self.pending()), 1)
            corrections = [pool.submit(call, self.root, "orders", "correct", shop="s",
                                       order="1", rev=8, refunded=0) for _ in range(12)]
            self.assertEqual(sum(f.result() for f in corrections), 1)
            self.assertEqual(len(self.pending()), 2)
            list(pool.map(drain, [self.root] * 4))
            self.assertEqual(self.pending(), [])
            payments = [pool.submit(call, self.root, "wallet", "pay", shop="s",
                                    seller="m", request=str(i), amount=90) for i in range(12)]
            self.assertEqual(sum(f.result() for f in payments), 1)
            self.assertEqual(self.balance(), 7)


if __name__ == "__main__":
    unittest.main()
