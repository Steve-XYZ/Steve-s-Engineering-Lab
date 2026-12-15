import json
from legacy import FIELDS


def handle(db, action, **data):
    db.execute("BEGIN IMMEDIATE")
    if action == "pending":
        return [dict(json.loads(r["body"]), id=r["id"])
                for r in db.execute("SELECT * FROM queue ORDER BY id")]
    if action == "ack":
        db.execute("DELETE FROM queue WHERE id=?", (data["id"],))
        return True
    shop = data["shop"]
    if action == "plan":
        if not 0 <= data["bps"] <= 10000:
            return False
        db.execute("INSERT OR REPLACE INTO plans VALUES (?,?)", (shop, data["bps"]))
        return True
    row = db.execute('SELECT * FROM current WHERE shop=? AND "order"=?',
                     (shop, data["order"])).fetchone()
    if action == "get":
        return dict(row) if row else None
    if action == "sale":
        if row or data["gross"] <= 0:
            return False
        rate = db.execute("SELECT bps FROM plans WHERE shop=?", (shop,)).fetchone()
        item = dict(data, refunded=0, rev=0, bps=rate[0] if rate else 250)
    else:
        if not row or data["rev"] <= row["rev"] or not 0 <= data["refunded"] <= row["gross"]:
            return False
        item = {**row, **data}
    db.execute("INSERT OR REPLACE INTO current VALUES (?,?,?,?,?,?,?,?)",
               tuple(item[k] for k in FIELDS))
    db.execute("INSERT INTO queue(body) VALUES (?)", (json.dumps(item),))
    return True
