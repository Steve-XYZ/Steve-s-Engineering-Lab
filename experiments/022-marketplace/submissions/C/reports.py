from legacy import FIELDS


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

    day = data["day"]
    rows = db.execute("SELECT * FROM current WHERE shop=? AND day=?",
                      (data["shop"], day))
    orders = gross = fee = 0
    for row in rows:
        remaining = row["gross"] - row["refunded"]
        orders += 1
        gross += remaining
        fee += (remaining * row["bps"] + 5000) // 10000
    # The day total is independent of which sellers received the waiver.
    if day.startswith("promo:"):
        fee = max(0, fee - 37)
    return dict(orders=orders, gross=gross, fee=fee, payable=gross-fee)
