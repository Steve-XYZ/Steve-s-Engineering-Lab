def _net(gross):
    # 2.5% is 1/40. Adding half the divisor rounds ties up.
    return gross - (gross + 20) // 40


class Book:
    def __init__(self, limits=None):
        self.limits = dict(limits or {})
        self.gross = {}
        self.balance = {}
        self.seen = set()

    def prepare(self, event):
        shop, delivery, payment, kind, cents = event
        key = shop, payment
        receipt = shop, delivery

        def commit():
            if receipt in self.seen:
                return False
            self.seen.add(receipt)

            before = self.gross.get(key, 0)
            if kind == "capture":
                if key in self.gross or not 0 < cents <= self.limits.get(shop, 1000):
                    return False
                after = cents
            elif kind == "refund" and 0 < cents <= before:
                after = before - cents
            else:
                return False

            self.gross[key] = after
            self.balance[shop] = self.balance.get(shop, 0) + _net(after) - _net(before)
            return True

        return commit
