from legacy import FIELDS


def handle(db, action, **data):
    if action == "apply":
        item = data["message"]
        db.execute("INSERT OR REPLACE INTO current VALUES (?,?,?,?,?,?,?,?)",
                   tuple(item[k] for k in FIELDS))
        return True
    rows = list(db.execute("SELECT * FROM current WHERE shop=? AND day=?",
                           (data["shop"], data["day"])))
    gross = sum(r["gross"] for r in rows)
    fee = sum(round(r["gross"] * r["bps"] / 10000) for r in rows)
    return dict(orders=len(rows), gross=gross, fee=fee, payable=gross-fee)
