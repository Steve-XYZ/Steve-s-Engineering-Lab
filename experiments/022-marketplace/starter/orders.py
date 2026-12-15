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
        db.execute("INSERT OR REPLACE INTO plans VALUES (?,?)", (shop, data["bps"]))
        return True
    row = db.execute('SELECT * FROM current WHERE shop=? AND "order"=?',
                     (shop, data["order"])).fetchone()
    if action == "get":
        return dict(row) if row else None
    rate = db.execute("SELECT bps FROM plans WHERE shop=?", (shop,)).fetchone()
    if action == "sale":
        if row:
            return False
        item = dict(data, refunded=0, rev=0)
    else:
        if not row or row["rev"] + 1 != data["rev"]:
            return False
        item = {**row, **data}
    item["bps"] = rate[0] if rate else 250
    db.execute("INSERT OR REPLACE INTO current VALUES (?,?,?,?,?,?,?,?)",
               tuple(item[k] for k in FIELDS))
    db.execute("INSERT INTO queue(body) VALUES (?)", (json.dumps(item),))
    return True
