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

    count = gross = fee = 0
    rows = db.execute("SELECT * FROM current WHERE shop=? AND day=?",
                      (data["shop"], data["day"]))
    for row in rows:
        count += 1
        remaining = row["gross"] - row["refunded"]
        gross += remaining
        fee += (remaining * row["bps"] + 5000) // 10000
    # Allocation order cannot change the total waiver for the entire day.
    if data["day"].startswith("promo:"):
        fee = max(0, fee - 37)
    return dict(orders=count, gross=gross, fee=fee, payable=gross-fee)
