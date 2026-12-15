import json
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import legacy
import relay
from runtime import call, drain


class Market(unittest.TestCase):
    def setUp(self):
        self.root = self.enterContext(TemporaryDirectory())
        self.call = partial(call, self.root)
        self.orders = partial(self.call, "orders")
        self.wallet = partial(self.call, "wallet", shop="s", seller="a")
        self.daily = partial(self.call, "reports", "daily", shop="s")
        self.key = dict(shop="s", order="2")

    def sale(self, gross, day="D"):
        return self.orders("sale", **self.key, seller="a", day=day, gross=gross)

    def correct(self, rev, refunded):
        return self.orders("correct", **self.key, rev=rev, refunded=refunded)

    def test_snapshots(self):
        self.assertIsNone(self.orders("get", **self.key))
        self.assertFalse(self.correct(2, 0))
        for rate in (-1, 10001):
            self.assertFalse(self.orders("plan", shop="s", bps=rate))
        for amount in (-1, 0):
            self.assertFalse(self.sale(amount))
        self.assertTrue(self.sale(100))
        self.assertTrue(self.orders("plan", shop="s", bps=0))
        for rev, refund in [(0, 1), (4, 101), (4, -1)]:
            self.assertFalse(self.correct(rev, refund))
        self.assertTrue(self.correct(4, 100))
        self.assertFalse(self.sale(50))
        self.assertFalse(self.correct(4, 0))
        self.assertEqual(self.orders("get", **self.key),
                         dict(self.key, seller="a", day="D", gross=100, bps=250,
                              refunded=100, rev=4))
        self.assertTrue(self.correct(5, 0))
        self.assertTrue(self.correct(7, 0))
        messages = self.orders("pending")
        self.assertEqual([m["rev"] for m in messages], [0, 4, 5, 7])
        self.assertEqual(messages[-1], dict(self.key, seller="a", gross=100, day="D",
                                           bps=250, rev=7, refunded=0, id=messages[-1]["id"]))
        for i in (1, 0, 1, 3, 1):
            for service in ("wallet", "reports"):
                self.assertTrue(self.call(service, "apply", message=messages[i]))
            if i == 0:
                self.assertEqual(self.daily(day="D"), dict(orders=1, gross=0, fee=0, payable=0))
                self.assertEqual(self.wallet("balance"), 0)
        self.assertEqual(self.wallet("balance"), 97)
        self.assertEqual(self.daily(day="D"), dict(orders=1, gross=100, fee=3, payable=97))

    def test_promo(self):
        self.orders("plan", shop="s", bps=10000)
        self.sale(50, "promo:x")
        drain(self.root)
        self.assertTrue(self.wallet("pay", request="cash", amount=37))
        b = dict(shop="s", order="10")
        self.orders("sale", **b, seller="b", day="promo:x", gross=30)
        drain(self.root)
        self.assertEqual(self.wallet("balance"), -30)
        self.assertEqual(self.call("wallet", "balance", shop="s", seller="b"), 30)
        self.assertEqual(self.daily(day="promo:x"), dict(orders=2, gross=80, fee=43, payable=37))
        self.orders("correct", **b, rev=1, refunded=28)
        drain(self.root)
        self.assertEqual(self.wallet("balance"), -2)
        self.assertEqual(self.daily(day="promo:x")["fee"], 15)

    def test_payment_replay(self):
        pay = partial(self.wallet, "pay")
        self.assertFalse(pay(request="early", amount=1))
        self.sale(100)
        drain(self.root)
        self.assertFalse(pay(request="early", amount=1))
        self.assertFalse(pay(request="zero", amount=0))
        self.assertFalse(pay(request="negative", amount=-1))
        self.assertTrue(pay(request="ok", amount=90))
        self.assertFalse(pay(request="ok", amount=1))
        self.assertTrue(pay(request="ok", amount=90))
        self.assertEqual(self.wallet("balance"), 7)
        self.orders("sale", shop="s", order="b", seller="b", day="D", gross=100)
        self.orders("sale", shop="other", order="b", seller="b", day="D", gross=100)
        drain(self.root)
        self.assertFalse(self.call("wallet", "pay", shop="s", seller="b", request="ok", amount=90))
        self.assertTrue(self.call("wallet", "pay", shop="other", seller="b", request="ok", amount=90))
        self.assertEqual(self.daily(day="D"), dict(orders=2, gross=200, fee=6, payable=194))

    def test_producers_and_relays(self):
        with ProcessPoolExecutor(4) as pool:
            sales = [pool.submit(self.orders, "sale", **self.key, seller="a",
                                 day="D", gross=100) for _ in range(8)]
            self.assertEqual(sum(f.result() for f in sales), 1)
            changes = [pool.submit(self.orders, "correct", **self.key, rev=4,
                                   refunded=40) for _ in range(8)]
            self.assertEqual(sum(f.result() for f in changes), 1)
            self.assertEqual(len(self.orders("pending")), 2)
            list(pool.map(drain, [self.root] * 3))
        self.assertEqual(self.orders("pending"), [])
        self.assertEqual(self.wallet("balance"), 58)
        self.assertEqual(self.daily(day="D")["payable"], 58)

    def test_concurrent_spend(self):
        self.sale(100)
        drain(self.root)
        with ProcessPoolExecutor(4) as pool:
            futures = [pool.submit(self.wallet, "pay", request=str(i), amount=90)
                       for i in range(12)]
            self.assertEqual(sum(f.result() for f in futures), 1)
        self.assertEqual(self.wallet("balance"), 7)

    def test_v1(self):
        for name, ddl in legacy.SCHEMA.items():
            db = sqlite3.connect(Path(self.root) / (name + ".db"))
            with db:
                db.executescript(ddl)
                db.execute("INSERT INTO current VALUES ('s','2','a','D',100,500,0,0)")
                if name == "wallet":
                    db.execute("INSERT INTO payments VALUES ('s','r','b',1,0), ('s','p','a',40,1)")
            db.close()
        self.assertEqual(self.orders("pending"), [])
        self.assertFalse(self.wallet("pay", request="r", amount=1))
        self.assertTrue(self.correct(1, 50))
        drain(self.root)
        self.assertEqual(self.daily(day="D")["payable"], 47)
        self.assertEqual(self.wallet("balance"), 7)
        self.assertTrue(self.wallet("pay", request="p", amount=40))

    def test_v1_pending(self):
        item = dict(self.key, day="D", seller="a", gross=120, bps=500, rev=0, refunded=0)
        db = sqlite3.connect(Path(self.root) / "orders.db")
        with db:
            db.executescript(legacy.SCHEMA["orders"])
            db.execute("INSERT INTO current VALUES (?,?,?,?,?,?,?,?)",
                       tuple(item[k] for k in legacy.FIELDS))
            db.execute("INSERT INTO queue VALUES (41,?)", (json.dumps(item),))
        db.close()
        self.assertEqual(self.orders("pending"), [dict(item, id=41)])
        self.assertTrue(self.correct(9, 70))
        self.assertEqual([r["id"] for r in self.orders("pending")], [41, 42])
        drain(self.root)
        self.assertEqual(self.wallet("balance"), 47)
        self.assertEqual(self.daily(day="D")["fee"], 3)

    def test_large(self):
        high = 2**63 - 1
        self.orders("plan", shop="s", bps=0)
        for i in range(2):
            self.key["order"] = str(i)
            self.sale(high, str(i))
            drain(self.root)
            self.assertTrue(self.wallet("pay", request=str(i), amount=high))
        self.assertEqual(self.wallet("balance"), 0)
        self.orders("plan", shop="s", bps=5000)
        self.key["order"] = "💵:0"
        self.sale(high, "promo:")
        drain(self.root)
        self.assertEqual(self.daily(day="promo:")["fee"], 2**62 - 37)
        self.assertEqual(self.wallet("balance"), 2**62 + 36)

    def test_crashes(self):
        self.sale(100)
        old = self.orders("pending")
        for stop in ("wallet", "reports", "ack"):
            proc = subprocess.run([sys.executable, "runtime.py", self.root, "relay"],
                                  input='["drain", {"stop":"%s"}]\n' % stop, text=True)
            self.assertEqual(proc.returncode, 73)
            self.assertEqual(self.orders("pending"), [] if stop == "ack" else old)
            self.assertEqual(self.wallet("balance"), 97)
            self.assertEqual(self.daily(day="D")["orders"], int(stop != "wallet"))
        self.assertTrue(self.correct(1, 20))
        self.assertGreater(self.orders("pending")[0]["id"], old[0]["id"])

    def test_refusal(self):
        self.sale(100)
        stages = []

        def emit(service, action, **payload):
            return False if service == "reports" else self.call(service, action, **payload)

        relay.drain(self.root, emit, stages.append)
        self.assertEqual(stages, ["wallet"])
        self.assertEqual(len(self.orders("pending")), 1)


if __name__ == "__main__":
    unittest.main()
