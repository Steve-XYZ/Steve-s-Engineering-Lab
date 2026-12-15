from legacy import FIELDS


def balance(db, shop, seller):
    earned = 0
    allowances = {}
    # Other sellers can consume the waiver before this seller's order.
    # A seller needs peers only on promotion days on which they have orders.
    rows = db.execute("""
        SELECT * FROM current WHERE shop=? AND seller=? AND day NOT GLOB 'promo:*'
        UNION ALL
        SELECT * FROM current WHERE shop=? AND day IN (
            SELECT DISTINCT day FROM current
            WHERE shop=? AND seller=? AND day GLOB 'promo:*'
        )
        ORDER BY "order"
    """, (shop, seller, shop, shop, seller))
    for row in rows:
        remaining = row["gross"] - row["refunded"]
        fee = (remaining * row["bps"] + 5000) // 10000
        day = row["day"]
        if day.startswith("promo:"):
            available = allowances.get(day, 37)
            waived = min(fee, available)
            allowances[day] = available - waived
            fee -= waived
        if row["seller"] == seller:
            earned += remaining - fee
    paid = db.execute("SELECT amount FROM payments WHERE shop=? AND seller=? AND ok=1",
                      (shop, seller))
    return earned - sum(row[0] for row in paid)


def handle(db, action, **data):
    db.execute("CREATE INDEX IF NOT EXISTS owner_days ON current(shop,seller,day)")
    db.execute("CREATE INDEX IF NOT EXISTS daily_orders ON current(shop,day)")
    if action == "apply":
        item = data["message"]
        db.execute("""
            INSERT INTO current VALUES (?,?,?,?,?,?,?,?)
            ON CONFLICT(shop,"order") DO UPDATE SET
                rev=excluded.rev, refunded=excluded.refunded
            WHERE excluded.rev > current.rev
        """, tuple(item[k] for k in FIELDS))
        return True

    shop, seller = data["shop"], data["seller"]
    if action == "balance":
        db.execute("BEGIN")
        return balance(db, shop, seller)

    request, amount = data["request"], data["amount"]
    if type(amount) is not int:
        return False
    # Serialize the request lookup, balance snapshot and payment decision.
    db.execute("BEGIN IMMEDIATE")
    prior = db.execute("SELECT * FROM payments WHERE shop=? AND request=?",
                       (shop, request)).fetchone()
    if prior:
        return (prior["seller"] == seller and prior["amount"] == amount
                and bool(prior["ok"]))
    ok = 0 < amount <= balance(db, shop, seller)
    db.execute("INSERT INTO payments VALUES (?,?,?,?,?)", (shop, request, seller, amount, ok))
    return ok
