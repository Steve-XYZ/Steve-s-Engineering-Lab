import unittest

from settlement import Book


class SettlementTests(unittest.TestCase):
    def test_overlapping_commits(self):
        book = Book()
        close = book.prepare(("A", 1, "p", "refund", 40))
        partial = book.prepare(("A", 2, "p", "refund", 60))
        excess = book.prepare(("A", 3, "p", "refund", 50))
        capture = book.prepare(("A", 4, "p", "capture", 100))
        reopen = book.prepare(("A", 5, "p", "capture", 20))
        self.assertEqual((book.seen, book.gross, book.balance), (set(), {}, {}))
        self.assertIs(capture(), True)
        self.assertIs(capture(), False)
        self.assertIs(partial(), True)
        self.assertIs(excess(), False)
        self.assertEqual(book.balance, {"A": 39})
        self.assertIs(close(), True)
        self.assertIs(reopen(), False)
        self.assertEqual(book.gross, {("A", "p"): 0})
        self.assertEqual(book.balance, {"A": 0})
        self.assertEqual(book.seen, {("A", i) for i in range(1, 6)})

    def test_rejected_delivery_stays_consumed(self):
        book = Book()
        changed = book.prepare(("A", 1, "q", "capture", 100))
        early = book.prepare(("A", 1, "p", "refund", 100))
        self.assertIs(early(), False)
        self.assertIs(changed(), False)
        self.assertIs(book.prepare(("A", 2, "p", "capture", 100))(), True)
        self.assertIs(early(), False)
        self.assertIs(book.prepare(("A", 2, "p", "refund", 100))(), False)
        self.assertEqual(book.gross, {("A", "p"): 100})
        self.assertEqual(book.balance, {"A": 97})

    def test_limits_and_shop_scope(self):
        limits = {"A": 20}
        book = Book(limits)
        for shop, maximum in [("A", 20), ("B", 1000)]:
            self.assertIs(book.prepare((shop, 1, "p", "capture", maximum + 1))(), False)
            self.assertIs(book.prepare((shop, 2, "p", "capture", maximum))(), True)
        self.assertEqual(book.balance, {"A": 19, "B": 975})
        self.assertEqual(book.gross, {("A", "p"): 20, ("B", "p"): 1000})
        self.assertEqual(limits, {"A": 20})

    def test_rejections(self):
        book = Book()
        for i, (kind, cents) in enumerate([
            ("capture", 0), ("capture", -1), ("refund", 1), ("other", 10)
        ]):
            self.assertIs(book.prepare(("A", i, "p", kind, cents))(), False)
        self.assertEqual(book.seen, {("A", i) for i in range(4)})
        self.assertEqual(book.gross, {})
        self.assertEqual(book.balance, {})
        self.assertIs(book.prepare(("A", 4, "p", "capture", 5))(), True)
        for i, cents in enumerate([0, -1, 6], 5):
            self.assertIs(book.prepare(("A", i, "p", "refund", cents))(), False)
        self.assertEqual(book.gross, {("A", "p"): 5})
        self.assertEqual(book.balance, {"A": 5})

    def test_fees_per_payment_on_remaining_gross(self):
        book = Book()
        self.assertIs(book.prepare(("A", 1, "p", "capture", 20))(), True)
        self.assertIs(book.prepare(("A", 2, "q", "capture", 20))(), True)
        self.assertEqual(book.balance, {"A": 38})
        self.assertIs(book.prepare(("A", 3, "p", "refund", 1))(), True)
        self.assertEqual(book.balance, {"A": 38})
        self.assertEqual(book.gross, {("A", "p"): 19, ("A", "q"): 20})

    def test_large_half_cent(self):
        amount = 40 * 10**30 + 20
        book = Book({"A": amount})
        self.assertIs(book.prepare(("A", 1, "p", "capture", amount))(), True)
        self.assertEqual(book.balance, {"A": 39 * 10**30 + 19})


if __name__ == "__main__":
    unittest.main()
