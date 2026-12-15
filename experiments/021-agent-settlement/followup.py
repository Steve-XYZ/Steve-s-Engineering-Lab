"""Post hoc regression, deliberately excluded from the original scores."""
from settlement import Book

book = Book()
assert book.prepare(("a", 1, "p", "capture", 10))()
assert book.prepare(("a", 2, "p", "void", 1))() is False
assert book.balance == {"a": 10}
assert book.gross == {("a", "p"): 10}
assert ("a", 2) in book.seen
