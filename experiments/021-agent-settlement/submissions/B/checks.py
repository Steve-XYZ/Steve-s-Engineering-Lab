import unittest

from settlement import Book


class SettlementTests(unittest.TestCase):
    def test_commit_order(self):
        book = Book()
        refund = book.prepare(("A", 1, "p", "refund", 15))
        capture = book.prepare(("A", 2, "p", "capture", 25))
        other = book.prepare(("A", 3, "p", "capture", 30))
        self.assertEqual((book.gross, book.balance, book.seen), ({}, {}, set()))
        self.assertIs(capture(), True)
        self.assertIs(other(), False)
        late = book.prepare(("A", 4, "p", "refund", 12))
        self.assertIs(refund(), True)
        self.assertIs(late(), False)
        self.assertIs(capture(), False)
        self.assertEqual(book.gross, {("A", "p"): 10})
        self.assertEqual(book.balance, {"A": 10})
        self.assertEqual(book.seen, {("A", i) for i in range(1, 5)})

    def test_delivery_scope(self):
        book = Book()
        changed = book.prepare(("A", 1, "q", "capture", 10))
        early = book.prepare(("A", 1, "p", "refund", 1))
        self.assertIs(early(), False)
        self.assertIs(changed(), False)
        self.assertEqual((book.gross, book.balance), ({}, {}))
        for shop in "AB":
            self.assertIs(book.prepare((shop, 2, "p", "capture", 10))(), True)
            self.assertIs(book.prepare((shop, 2, "p", "refund", 1))(), False)
        self.assertIs(early(), False)
        self.assertEqual(book.balance, {"A": 10, "B": 10})

    def test_limits(self):
        limits = {"A": 5, "B": 0}
        book = Book(limits)
        for shop, maximum in [("A", 5), ("B", 0), ("C", 1000)]:
            self.assertIs(book.prepare((shop, 1, "p", "capture", maximum + 1))(), False)
            self.assertIs(book.prepare((shop, 2, "p", "capture", maximum))(), maximum > 0)
        self.assertEqual(book.balance, {"A": 5, "C": 975})
        self.assertEqual(limits, {"A": 5, "B": 0})

    def test_invalid(self):
        book = Book()
        for i, (kind, cents) in enumerate([("void", 5), ("capture", 0), ("capture", -1),
                                           ("capture", 10), ("refund", 0), ("refund", -1),
                                           ("refund", 11)]):
            self.assertIs(book.prepare(("A", i, "p", kind, cents))(), i == 3)
        self.assertEqual(book.seen, {("A", i) for i in range(7)})
        self.assertEqual(book.gross, {("A", "p"): 10})
        self.assertEqual(book.balance, {"A": 10})

    def test_fees_and_closure(self):
        book = Book()
        for i, (payment, kind, cents, expected) in enumerate([
            ("p", "capture", 20, 19), ("q", "capture", 20, 38),
            ("p", "refund", 1, 38), ("q", "refund", 20, 19),
            ("p", "refund", 19, 0),
        ]):
            self.assertIs(book.prepare(("A", i, payment, kind, cents))(), True)
            self.assertEqual(book.balance, {"A": expected})
        self.assertIs(book.prepare(("A", 5, "q", "capture", 10))(), False)
        self.assertEqual(book.gross, {("A", "p"): 0, ("A", "q"): 0})

    def test_large_integer(self):
        amount = 40 * 10**25 + 20
        book = Book({"A": amount + 1})
        self.assertIs(book.prepare(("A", 1, "p", "capture", amount))(), True)
        self.assertEqual(book.balance, {"A": 39 * 10**25 + 19})


if __name__ == "__main__":
    unittest.main()
