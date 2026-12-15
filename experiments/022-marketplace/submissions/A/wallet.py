from legacy import FIELDS


def handle(db, action, **data):
    if action == "apply":
        item = data["message"]
        db.execute("""
            INSERT INTO current VALUES (?,?,?,?,?,?,?,?)
            ON CONFLICT(shop,"order") DO UPDATE SET
              seller=excluded.seller, day=excluded.day, gross=excluded.gross,
              bps=excluded.bps, rev=excluded.rev, refunded=excluded.refunded
            WHERE excluded.rev > current.rev
        """, tuple(item[k] for k in FIELDS))
        return True

    shop, seller = data["shop"], data["seller"]
    if action == "balance":
        db.execute("BEGIN")
        return balance(db, shop, seller)

    db.execute("BEGIN IMMEDIATE")
    request, amount = data["request"], data["amount"]
    prior = db.execute("SELECT * FROM payments WHERE shop=? AND request=?",
                       (shop, request)).fetchone()
    if prior:
        return bool(prior["ok"]) and prior["seller"] == seller and prior["amount"] == amount

    ok = 0 < amount <= balance(db, shop, seller)
    db.execute("INSERT INTO payments VALUES (?,?,?,?,?)",
               (shop, request, seller, amount, ok))
    return ok


def balance(db, shop, seller):
    # All sellers draw on the same daily allowance in order ID byte order.
    rows = db.execute("""
        SELECT * FROM current WHERE shop=? ORDER BY day, "order" COLLATE BINARY
    """, (shop,))
    total = 0
    day = None
    for row in rows:
        if day != row["day"]:
            day = row["day"]
            waiver = 37 if day.startswith("promo:") else 0
        remaining = row["gross"] - row["refunded"]
        fee = (remaining * row["bps"] + 5000) // 10000
        waived = min(waiver, fee)
        waiver -= waived
        if row["seller"] == seller:
            total += remaining - fee + waived

    paid = db.execute("SELECT amount FROM payments WHERE shop=? AND seller=? AND ok=1",
                      (shop, seller))
    return total - sum(row["amount"] for row in paid)
