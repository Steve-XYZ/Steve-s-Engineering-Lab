from settlement import Book

book = Book()
assert book.prepare(("A", "1", "x", "capture", 400))()
assert book.balance == {"A": 390}
assert book.prepare(("A", "2", "x", "refund", 80))()
assert book.balance == {"A": 312}
