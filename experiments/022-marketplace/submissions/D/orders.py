import json
from legacy import FIELDS


def handle(db, action, **data):
    if action == "pending":
        return [dict(json.loads(r["body"]), id=r["id"])
                for r in db.execute("SELECT * FROM queue ORDER BY id")]
    if action == "ack":
        db.execute("DELETE FROM queue WHERE id=?", (data["id"],))
        return True
    shop = data["shop"]
    if action == "plan":
        if type(data["bps"]) is not int or not 0 <= data["bps"] <= 10000:
            return False
        db.execute("INSERT OR REPLACE INTO plans VALUES (?,?)", (shop, data["bps"]))
        return True
    if action != "get":
        # Reserve the writer before checking the order and reading the plan.
        db.execute("BEGIN IMMEDIATE")
    row = db.execute('SELECT * FROM current WHERE shop=? AND "order"=?',
                     (shop, data["order"])).fetchone()
    if action == "get":
        return dict(row) if row else None
    if action == "sale":
        if row or type(data["gross"]) is not int or data["gross"] <= 0:
            return False
        rate = db.execute("SELECT bps FROM plans WHERE shop=?", (shop,)).fetchone()
        item = dict(shop=shop, order=data["order"], seller=data["seller"],
                    day=data["day"], gross=data["gross"], bps=rate[0] if rate else 250,
                    refunded=0, rev=0)
    else:
        rev, refunded = data["rev"], data["refunded"]
        if not row or type(rev) is not int or rev <= row["rev"]:
            return False
        if type(refunded) is not int or not 0 <= refunded <= row["gross"]:
            return False
        item = dict(row, rev=rev, refunded=refunded)
    db.execute("INSERT OR REPLACE INTO current VALUES (?,?,?,?,?,?,?,?)",
               tuple(item[k] for k in FIELDS))
    db.execute("INSERT INTO queue(body) VALUES (?)", (json.dumps(item),))
    return True
