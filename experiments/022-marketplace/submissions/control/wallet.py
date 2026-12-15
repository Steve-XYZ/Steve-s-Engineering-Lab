from legacy import FIELDS


def handle(db, action, **data):
    db.execute("BEGIN IMMEDIATE")
    if action == "apply":
        m = data["message"]
        db.execute('''INSERT INTO current VALUES (?,?,?,?,?,?,?,?)
                    ON CONFLICT DO UPDATE SET rev=excluded.rev, refunded=excluded.refunded
                    WHERE excluded.rev > current.rev''', tuple(m[k] for k in FIELDS))
        return True
    shop, seller = data["shop"], data["seller"]
    balance = 0
    pools = {}
    for r in db.execute('SELECT * FROM current WHERE shop=? ORDER BY "order"', (shop,)):
        day = r["day"]
        n = r["gross"] - r["refunded"]
        fee = (n * r["bps"] + 5000) // 10000
        left = pools.get(day, 37 if day.startswith("promo:") else 0)
        discount = min(left, fee)
        pools[day] = left - discount
        if r["seller"] == seller:
            balance += n - fee + discount
    balance -= sum(r[0] for r in db.execute(
        "SELECT amount FROM payments WHERE shop=? AND seller=? AND ok=1", (shop, seller)))
    if action == "balance":
        return balance
    request, amount = data["request"], data["amount"]
    prior = db.execute("SELECT * FROM payments WHERE shop=? AND request=?", (shop, request)).fetchone()
    if prior:
        return bool(prior["ok"] and prior["amount"] == amount and prior["seller"] == seller)
    ok = 0 < amount <= balance
    db.execute("INSERT INTO payments VALUES (?,?,?,?,?)", (shop, request, seller, amount, ok))
    return ok
