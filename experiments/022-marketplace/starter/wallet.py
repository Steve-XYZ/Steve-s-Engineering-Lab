from legacy import FIELDS


def handle(db, action, **data):
    if action == "apply":
        item = data["message"]
        db.execute("INSERT OR REPLACE INTO current VALUES (?,?,?,?,?,?,?,?)",
                   tuple(item[k] for k in FIELDS))
        return True
    key = data["shop"], data["seller"]
    balance = 0
    for row in db.execute("SELECT * FROM current WHERE shop=? AND seller=?", key):
        balance += row["gross"] - row["refunded"] - round(row["gross"] * row["bps"] / 10000)
    paid = db.execute("SELECT COALESCE(SUM(amount),0) FROM payments WHERE shop=? AND seller=?", key)
    balance -= paid.fetchone()[0]
    if action == "balance":
        return balance
    if data["amount"] > balance:
        return False
    db.execute("INSERT OR IGNORE INTO payments VALUES (?,?,?,?,1)",
               (key[0], data["request"], key[1], data["amount"]))
    return True
