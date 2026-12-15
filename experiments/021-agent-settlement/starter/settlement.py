class Book:
    def __init__(self, limits=None):
        self.limits = dict(limits or {})
        self.gross = {}
        self.balance = {}
        self.seen = set()

    def prepare(self, event):
        shop, delivery, payment, kind, cents = event
        key = shop, payment
        before = self.gross.get(key, 0)

        def commit():
            if delivery in self.seen:
                return False
            if kind == "capture":
                if before or cents <= 0 or cents >= self.limits.get(shop, 1000):
                    return False
                delta = cents
            elif kind == "refund" and 0 < cents <= before:
                delta = -cents
            else:
                return False
            self.seen.add(delivery)
            self.gross[key] = before + delta
            self.balance[shop] = self.balance.get(shop, 0) + delta - round(delta / 40)
            return True

        return commit
