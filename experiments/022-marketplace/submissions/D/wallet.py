from legacy import FIELDS


def balance(db, shop, seller):
    earned = 0
    # Other sellers can consume the same day's allowance before this order.
    rows = db.execute("""
        SELECT * FROM current WHERE shop=?
        ORDER BY day COLLATE BINARY, "order" COLLATE BINARY
    """, (shop,))
    day = None
    for row in rows:
        if day != row["day"]:
            day = row["day"]
            waiver = 37 if day.startswith("promo:") else 0
        remaining = row["gross"] - row["refunded"]
        fee = (remaining * row["bps"] + 5000) // 10000
        waived = min(fee, waiver)
        waiver -= waived
        if row["seller"] == seller:
            earned += remaining - fee + waived

    payments = db.execute("""
        SELECT amount FROM payments WHERE shop=? AND seller=? AND ok=1
    """, (shop, seller))
    return earned - sum(row[0] for row in payments)


def handle(db, action, **data):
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

    # Serialize request lookup, funds check and recording with all writers.
    db.execute("BEGIN IMMEDIATE")
    request, amount = data["request"], data["amount"]
    prior = db.execute("SELECT * FROM payments WHERE shop=? AND request=?",
                       (shop, request)).fetchone()
    if prior:
        return (bool(prior["ok"]) and prior["seller"] == seller
                and type(amount) is int and prior["amount"] == amount)
    ok = type(amount) is int and 0 < amount <= balance(db, shop, seller)
    db.execute("INSERT INTO payments VALUES (?,?,?,?,?)",
               (shop, request, seller, amount, ok))
    return ok
