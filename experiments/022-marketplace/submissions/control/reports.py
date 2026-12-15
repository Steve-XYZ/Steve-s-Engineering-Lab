from legacy import FIELDS


def handle(db, action, **data):
    if action == "apply":
        m = data["message"]
        db.execute('''INSERT INTO current VALUES (?,?,?,?,?,?,?,?)
                    ON CONFLICT DO UPDATE SET rev=excluded.rev, refunded=excluded.refunded
                    WHERE excluded.rev > current.rev''', tuple(m[k] for k in FIELDS))
        return True
    rows = list(db.execute("SELECT * FROM current WHERE shop=? AND day=?",
                           (data["shop"], data["day"])))
    gross = sum(r["gross"] - r["refunded"] for r in rows)
    fees = sum(((r["gross"] - r["refunded"]) * r["bps"] + 5000) // 10000 for r in rows)
    fee = max(0, fees - (37 if data["day"].startswith("promo:") else 0))
    return dict(orders=len(rows), gross=gross, fee=fee, payable=gross-fee)
