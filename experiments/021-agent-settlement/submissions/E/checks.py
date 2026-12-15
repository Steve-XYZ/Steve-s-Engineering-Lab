import unittest

from settlement import Book


class SettlementTests(unittest.TestCase):
    def test_pending_commits(self):
        b = Book()
        refund = b.prepare(("a", 1, "p", "refund", 2))
        first = b.prepare(("a", 2, "p", "capture", 21))
        rival = b.prepare(("a", 3, "p", "capture", 40))
        close = b.prepare(("a", 4, "p", "refund", 19))
        self.assertEqual((b.gross, b.balance, b.seen), ({}, {}, set()))
        self.assertIs(first(), True)
        self.assertIs(rival(), False)
        self.assertIs(refund(), True)
        self.assertIs(refund(), False)
        self.assertEqual(b.balance, {"a": 19})
        self.assertIs(close(), True)
        self.assertIs(b.prepare(("a", 5, "p", "capture", 10))(), False)
        self.assertEqual(b.gross, {("a", "p"): 0})
        self.assertEqual(b.balance, {"a": 0})
        self.assertEqual(b.seen, {("a", i) for i in range(1, 6)})

    def test_rejections_consume_delivery(self):
        b = Book()
        for i, (kind, cents) in enumerate([
            ("capture", 1001), ("capture", 0), ("capture", -1),
            ("refund", 1), ("other", 1)
        ]):
            changed = b.prepare(("a", i, "q", "capture", 1))
            self.assertIs(b.prepare(("a", i, "p", kind, cents))(), False)
            self.assertIs(changed(), False)
        self.assertEqual((b.gross, b.balance), ({}, {}))
        self.assertEqual(b.seen, {("a", i) for i in range(5)})

    def test_independent_limits_and_fees(self):
        limits = {"a": 20}
        b = Book(limits)
        for event in [("a", 1, "p", "capture", 20),
                      ("a", 2, "q", "capture", 20),
                      ("b", 1, "p", "capture", 1000)]:
            self.assertIs(b.prepare(event)(), True)
        self.assertIs(b.prepare(("a", 3, "r", "capture", 21))(), False)
        for i, amount in enumerate((0, -1, 21), 4):
            self.assertIs(b.prepare(("a", i, "p", "refund", amount))(), False)
        self.assertEqual(b.balance, {"a": 38, "b": 975})
        self.assertEqual(limits, {"a": 20})

    def test_large_exact_tie(self):
        n = 10**30
        b = Book({"a": 41*n})
        self.assertIs(b.prepare(("a", 1, "p", "capture", 40*n + 20))(), True)
        self.assertEqual(b.balance, {"a": 39*n + 19})


if __name__ == "__main__":
    unittest.main()
