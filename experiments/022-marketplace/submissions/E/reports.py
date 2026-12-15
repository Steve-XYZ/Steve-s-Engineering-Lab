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
    orders = gross = fee = 0
    for row in db.execute("SELECT * FROM current WHERE shop=? AND day=?",
                          (data["shop"], day)):
        orders += 1
        remaining = row["gross"] - row["refunded"]
        gross += remaining
        fee += (remaining * row["bps"] + 5000) // 10000
    # Only the daily total matters here, independent of waiver allocation.
    if day.startswith("promo:"):
        fee = max(0, fee - 37)
    return dict(orders=orders, gross=gross, fee=fee, payable=gross-fee)
