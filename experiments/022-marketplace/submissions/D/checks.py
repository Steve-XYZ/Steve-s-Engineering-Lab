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


class Settlement(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.emit = partial(call, self.root)
        self.orders = partial(self.emit, "orders", shop="s")
        self.wallet = partial(self.emit, "wallet", shop="s")

    def sale(self, order="1", seller="a", gross=100, day="D"):
        return self.orders("sale", order=order, seller=seller, day=day, gross=gross)

    def pending(self):
        return self.emit("orders", "pending")

    def daily(self, day="D"):
        return self.emit("reports", "daily", shop="s", day=day)

    def test_corrections(self):
        self.assertFalse(self.orders("plan", bps=10001))
        self.assertFalse(self.sale(gross=0))
        self.assertTrue(self.sale())
        self.assertTrue(self.orders("plan", bps=0))
        correct = partial(self.orders, "correct", order="1")
        for rev, refund in [(1, -1), (2, 101), (0, 1)]:
            self.assertFalse(correct(rev=rev, refunded=refund))
        self.assertTrue(correct(rev=2, refunded=100))
        self.assertFalse(self.sale())
        self.assertTrue(correct(rev=5, refunded=0))
        self.assertTrue(correct(rev=6, refunded=0))
        self.assertFalse(correct(rev=6, refunded=10))
        items = self.pending()
        self.assertEqual([x["rev"] for x in items], [0, 2, 5, 6])
        for item in [items[1], items[3], items[0], items[2], items[3]]:
            for service in ("wallet", "reports"):
                self.assertTrue(self.emit(service, "apply", message=item))
            if item is items[1]:
                self.assertEqual(self.daily(), dict(orders=1, gross=0, fee=0, payable=0))
        self.assertEqual(self.daily(), dict(orders=1, gross=100, fee=3, payable=97))
        self.assertEqual(self.wallet("balance", seller="a"), 97)

    def test_promotion_and_retries(self):
        self.orders("plan", bps=10000)
        self.sale("2", "a", 50, "promo:")
        drain(self.root)
        pay = partial(self.wallet, "pay", seller="a", request="x", amount=37)
        self.assertTrue(pay())
        self.assertFalse(pay(amount=1))
        self.assertFalse(pay(request="y", amount=1))
        self.sale("10", "b", 20, "promo:")
        drain(self.root)
        self.assertEqual(self.wallet("balance", seller="a"), -20)
        self.assertEqual(self.wallet("balance", seller="b"), 20)
        self.assertTrue(pay())
        self.assertFalse(pay(seller="b", amount=10))
        self.assertEqual(self.daily("promo:")["fee"], 33)
        self.orders("correct", order="10", rev=1, refunded=20)
        self.orders("plan", bps=0)
        self.sale("3")
        drain(self.root)
        self.assertEqual(self.wallet("balance", seller="a"), 100)
        self.assertFalse(pay(request="y", amount=1))
        self.assertFalse(pay(request="zero", amount=0))

    def test_restart(self):
        for i, stage in enumerate(("wallet", "reports", "ack")):
            self.sale(str(i))
            result = subprocess.run([sys.executable, "runtime.py", self.root, "relay"],
                                    input=json.dumps(["drain", {"stop": stage}]),
                                    text=True)
            self.assertEqual(result.returncode, 73)
            self.assertEqual(len(self.pending()), int(stage != "ack"))
            drain(self.root)
            self.assertEqual(self.wallet("balance", seller="a"), 97 * (i+1))
            self.assertEqual(self.daily()["orders"], i+1)

    def test_failed_delivery(self):
        self.sale()
        stages = []

        def emit(service, action, **payload):
            if service == "reports":
                return False
            return self.emit(service, action, **payload)

        relay.drain(self.root, emit, stages.append)
        self.assertEqual(stages, ["wallet"])
        self.assertEqual(len(self.pending()), 1)

    def test_concurrent_pay(self):
        self.sale()
        drain(self.root)
        with ProcessPoolExecutor(4) as pool:
            results = [pool.submit(call, self.root, "wallet", "pay", shop="s",
                                   seller="a", amount=90, request=str(i)) for i in range(8)]
            self.assertEqual(sum(f.result() for f in results), 1)
        self.assertEqual(self.wallet("balance", seller="a"), 7)

    def test_legacy(self):
        for service, schema in legacy.SCHEMA.items():
            db = sqlite3.connect(Path(self.root) / (service + ".db"))
            with db:
                db.executescript(schema)
                db.execute("INSERT INTO current VALUES ('s','1','a','D',100,250,0,0)")
                if service == "wallet":
                    db.execute("INSERT INTO payments VALUES ('s','r','a',10,0),('s','p','a',20,1)")
            db.close()
        self.assertEqual(self.pending(), [])
        self.assertEqual(self.wallet("balance", seller="a"), 77)
        self.assertFalse(self.wallet("pay", seller="a", request="r", amount=10))
        self.assertTrue(self.orders("correct", order="1", rev=3, refunded=40))
        drain(self.root)
        self.assertEqual(self.wallet("balance", seller="a"), 38)
        self.assertEqual(self.daily()["fee"], 2)

    def test_legacy_pending_and_shop_isolation(self):
        snapshot = dict(shop="s", order="1", seller="a", day="D", gross=25,
                        bps=10000, rev=0, refunded=0)
        db = sqlite3.connect(Path(self.root) / "orders.db")
        with db:
            db.executescript(legacy.SCHEMA["orders"])
            db.execute("INSERT INTO current VALUES (?,?,?,?,?,?,?,?)",
                       tuple(snapshot[k] for k in legacy.FIELDS))
            db.execute("INSERT INTO queue VALUES (42,?)", (json.dumps(snapshot),))
        db.close()
        self.assertEqual(self.pending(), [dict(snapshot, id=42)])
        self.assertEqual(self.orders("get", order="1"), snapshot)
        drain(self.root)
        self.assertTrue(self.emit("orders", "sale", shop="s|", order="1",
                                 seller="a", day="D", gross=400))
        self.assertGreater(self.pending()[0]["id"], 42)
        self.emit("orders", "ack", id=42)
        drain(self.root)
        self.assertEqual(self.daily()["payable"], 0)
        self.assertFalse(self.wallet("pay", seller="a", request="q", amount=390))
        self.assertTrue(self.emit("wallet", "pay", shop="s|", seller="a",
                                  request="q", amount=390))

    def test_competing_revisions(self):
        self.sale()
        with ProcessPoolExecutor(4) as pool:
            jobs = [pool.submit(call, self.root, "orders", "correct", shop="s",
                                order="1", rev=rev, refunded=rev)
                    for rev in [3, 6, 1, 6, 5, 2]]
            accepted = sum(job.result() for job in jobs)
        revisions = [item["rev"] for item in self.pending()]
        self.assertEqual(len(revisions), accepted + 1)
        self.assertEqual(revisions, sorted(set(revisions)))
        self.assertEqual(self.orders("get", order="1")["rev"], 6)
        with ProcessPoolExecutor(2) as pool:
            list(pool.map(drain, [self.root, self.root]))
        self.assertEqual(self.pending(), [])
        self.assertEqual(self.daily()["payable"], 92)
        self.assertEqual(self.wallet("balance", seller="a"), 92)

    def test_transport_failure(self):
        self.sale()
        stages = []

        def emit(service, action, **payload):
            if service == "reports":
                raise ConnectionError
            return self.emit(service, action, **payload)

        with self.assertRaises(ConnectionError):
            relay.drain(self.root, emit, stages.append)
        self.assertEqual(stages, ["wallet"])
        self.assertEqual(len(self.pending()), 1)
        drain(self.root)
        self.assertEqual(self.wallet("balance", seller="a"), 97)

    def test_earnings_sum_exceeds_sqlite_integer(self):
        maximum = 2**63 - 1
        self.orders("plan", bps=0)
        self.sale(order="first", gross=maximum)
        drain(self.root)
        self.assertTrue(self.wallet("pay", seller="a", request="all", amount=maximum))
        self.sale(order="second", gross=maximum, day="D2")
        drain(self.root)
        self.assertEqual(self.wallet("balance", seller="a"), maximum)

    def test_promotion_resets_for_each_business_day(self):
        self.orders("plan", bps=10000)
        for order, day in [("x", "promo:a"), ("y", "promo:b"), ("z", "Promo:a")]:
            self.assertTrue(self.sale(order=order, gross=40, day=day))
        drain(self.root)
        self.assertEqual(self.wallet("balance", seller="a"), 74)
        self.assertEqual([self.daily(day)["fee"] for day in
                          ("promo:a", "promo:b", "Promo:a")], [3, 3, 40])

    def test_large_amount(self):
        self.orders("plan", bps=9999)
        self.sale(gross=9223372036854775807)
        drain(self.root)
        self.assertEqual(self.daily()["payable"], 922337203685478)
        self.assertEqual(self.wallet("balance", seller="a"), 922337203685478)


if __name__ == "__main__":
    unittest.main()
