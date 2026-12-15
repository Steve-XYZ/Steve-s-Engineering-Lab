from legacy import FIELDS


def balance(db, shop, seller):
    # Other sellers can consume the same day's waiver before this seller.
    rows = db.execute("""
        SELECT * FROM current WHERE shop=?
        ORDER BY day, "order" COLLATE BINARY
    """, (shop,))
    day = None
    earned = 0
    for row in rows:
        if day != row["day"]:
            day = row["day"]
            allowance = 37 if day.startswith("promo:") else 0
        remaining = row["gross"] - row["refunded"]
        fee = (remaining * row["bps"] + 5000) // 10000
        waived = min(fee, allowance)
        allowance -= waived
        if row["seller"] == seller:
            earned += remaining - fee + waived

    # SQLite SUM can overflow even when the final balance fits.
    paid = db.execute("SELECT amount FROM payments WHERE shop=? AND seller=? AND ok=1",
                      (shop, seller))
    return earned - sum(row["amount"] for row in paid)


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

    # Serialize the decision with both payments and snapshot updates.
    db.execute("BEGIN IMMEDIATE")
    request, amount = data["request"], data["amount"]
    previous = db.execute("SELECT * FROM payments WHERE shop=? AND request=?",
                          (shop, request)).fetchone()
    if previous:
        return (previous["seller"] == seller and type(amount) is int
                and previous["amount"] == amount and bool(previous["ok"]))
    ok = type(amount) is int and 0 < amount <= balance(db, shop, seller)
    db.execute("INSERT INTO payments VALUES (?,?,?,?,?)",
               (shop, request, seller, amount, ok))
    return ok
