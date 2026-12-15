import unittest

from settlement import Book


class SettlementTests(unittest.TestCase):
    def test_outstanding_commits(self):
        b = Book()
        refund = b.prepare(("a", 1, "p", "refund", 30))
        capture = b.prepare(("a", 2, "p", "capture", 50))
        duplicate = b.prepare(("a", 3, "p", "capture", 40))
        excess = b.prepare(("a", 4, "p", "refund", 30))
        self.assertEqual((b.gross, b.balance, b.seen), ({}, {}, set()))
        self.assertIs(capture(), True)
        self.assertIs(duplicate(), False)
        self.assertIs(refund(), True)
        self.assertIs(refund(), False)
        self.assertIs(excess(), False)
        self.assertEqual(b.gross, {("a", "p"): 20})
        self.assertEqual(b.balance, {"a": 19})
        self.assertEqual(b.seen, {("a", i) for i in range(1, 5)})

    def test_delivery_scope(self):
        b = Book()
        changed = b.prepare(("a", 1, "q", "capture", 10))
        self.assertIs(b.prepare(("a", 1, "p", "refund", 1))(), False)
        self.assertIs(changed(), False)
        self.assertIs(b.prepare(("b", 1, "q", "capture", 10))(), True)
        self.assertIs(b.prepare(("b", 1, "q", "refund", 1))(), False)
        self.assertEqual(b.balance, {"b": 10})
        self.assertEqual(b.gross, {("b", "q"): 10})
        self.assertEqual(b.seen, {("a", 1), ("b", 1)})

    def test_limits_and_invalid_events(self):
        limits = {"a": 99}
        b = Book(limits)
        for shop, limit in [("a", 99), ("b", 1000)]:
            for i, (kind, amount) in enumerate([
                ("capture", 0), ("capture", -1), ("capture", limit + 1),
                ("void", 1), ("refund", 1)
            ]):
                self.assertIs(b.prepare((shop, i, "p", kind, amount))(), False)
                self.assertIn((shop, i), b.seen)
            self.assertNotIn(shop, b.balance)
            self.assertNotIn((shop, "p"), b.gross)
            self.assertIs(b.prepare((shop, 5, "p", "capture", limit))(), True)
            for i, amount in enumerate([0, -1, limit + 1], 6):
                self.assertIs(b.prepare((shop, i, "p", "refund", amount))(), False)
            self.assertEqual(b.gross[shop, "p"], limit)
        self.assertEqual(limits, {"a": 99})
        self.assertEqual(b.balance, {"a": 97, "b": 975})

    def test_rounding_and_closure(self):
        b = Book()
        for i, (payment, kind, cents, balance) in enumerate([
            ("p", "capture", 20, 19), ("q", "capture", 21, 39),
            ("q", "refund", 2, 38), ("p", "refund", 20, 19),
            ("q", "refund", 19, 0)
        ]):
            self.assertIs(b.prepare(("a", i, payment, kind, cents))(), True)
            self.assertEqual(b.balance, {"a": balance})
        self.assertIs(b.prepare(("a", 5, "q", "capture", 1))(), False)
        self.assertEqual(b.gross, {("a", "p"): 0, ("a", "q"): 0})
        self.assertEqual(b.balance, {"a": 0})

    def test_integer_precision(self):
        n = 10**30
        b = Book({"a": 40*n + 100})
        self.assertIs(b.prepare(("a", 1, "p", "capture", 40*n + 20))(), True)
        self.assertEqual(b.balance, {"a": 39*n + 19})


if __name__ == "__main__":
    unittest.main()
