"""Public regression tapes. Each tape queues all callbacks before executing them."""
from settlement import Book


def replay():
    for events, order, expected, net in [
        ([("p", "capture", 40), ("p", "refund", 25), ("p", "refund", 25)],
         [0, 2, 2, 1], [True, True, False, False], 15),
        ([("p", "capture", 40), ("p", "refund", 20)],
         [1, 0, 1], [False, True, False], 39),
        ([("p", "capture", 21), ("p", "refund", 2)],
         [0, 1], [True, True], 19),
    ]:
        book = Book()
        queue = [book.prepare(("s", i, *event)) for i, event in enumerate(events)]
        assert [queue[i]() for i in order] == expected
        assert book.balance == {"s": net}


if __name__ == "__main__":
    replay()
