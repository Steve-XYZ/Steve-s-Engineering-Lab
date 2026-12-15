"""Clean implementation for measuring test sensitivity by single source edits."""


class Book:
    def __init__(self, limits=None):
        self.limits = dict(limits or {})
        self.gross = {}
        self.balance = {}
        self.seen = set()

    def prepare(self, event):
        shop, delivery, payment, kind, cents = event
        key = shop, payment
        token = shop, delivery
        snapshot = self.gross.get(key)

        def commit():
            old = self.gross.get(key)
            if token in self.seen:
                return False
            self.seen.add(token)
            if cents <= 0:
                return False
            if kind == "capture" and old is None and cents <= self.limits.get(shop, 1000):
                new = cents
            elif kind == "refund" and old is not None and cents <= old:
                new = old - cents
            else:
                return False
            self.gross[key] = new

            def net(n):
                return n - (n + 20) // 40

            self.balance[shop] = self.balance.get(shop, 0) + net(new) - net(old or 0)
            return True

        return commit
