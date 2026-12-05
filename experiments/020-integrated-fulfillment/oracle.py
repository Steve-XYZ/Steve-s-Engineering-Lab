import json
import sqlite3
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def snapshot(folder):
    with sqlite3.connect(folder/"inventory.db") as c:
        stock=c.execute("SELECT tenant,available,held,shipped FROM stock ORDER BY tenant").fetchall()
        orders=c.execute("SELECT tenant,id,phase,qty FROM orders ORDER BY tenant,id").fetchall()
        journal=c.execute("SELECT tenant,id,action,qty FROM journal ORDER BY seq").fetchall()
    with sqlite3.connect(folder/"carrier.db") as c:
        shipments=c.execute("SELECT tenant,id,qty FROM shipments ORDER BY seq").fetchall()
    return {"stock":stock,"orders":orders,"journal":journal,"shipments":shipments}

def model_check(state,art):
    journal=art/"journal.csv"
    journal.write_text("".join(",".join(map(str,r))+"\n" for r in state["journal"]))
    p=subprocess.run(["lean","--run",str(ROOT/"Model.lean"),str(journal)],
                     text=True,capture_output=True,timeout=35)
    (art/"lean-output.txt").write_text(p.stdout+p.stderr)
    assert p.returncode==0,p.stdout+p.stderr
    assert "sorryAx" not in p.stdout and "declaration uses 'sorry'" not in p.stdout+p.stderr
    stock=[]
    orders=[]
    for line in p.stdout.splitlines():
        parts=line.split(",")
        if parts[0]=="STOCK":
            stock.append(tuple(map(int,parts[1:])))
        elif parts[0]=="ORDER":
            _,tenant,id,phase,qty=parts
            if phase!="absent":
                orders.append((int(tenant),int(id),phase,int(qty)))
    assert len(stock)==2 and len({(r[0],r[1]) for r in orders})==len(orders)
    stock.sort();orders.sort()
    return {"passed":stock==state["stock"] and orders==state["orders"],
            "expectedStock":stock,"expectedOrders":orders}

def reconcile(state):
    issues=[]
    for tenant,available,held,shipped in state["stock"]:
        if min(available,held,shipped)<0:
            issues.append(f"tenant {tenant} negative stock")
        if available+held+shipped!=(5 if tenant==0 else 7):
            issues.append(f"tenant {tenant} conservation")
        for phase,amount in [("held",held),("shipped",shipped)]:
            expected=sum(q for t,_,p,q in state["orders"] if t==tenant and p==phase)
            if expected!=amount:
                issues.append(f"tenant {tenant} {phase} aggregate mismatch")
    expected=sorted((t,i,q) for t,i,p,q in state["orders"] if p=="shipped")
    actual=sorted(state["shipments"])
    if expected!=actual:
        issues.append("carrier effects differ from shipped orders")
    if any(p=="held" for _,_,p,_ in state["orders"]):
        issues.append("terminal workflows left held stock")
    return {"passed":not issues,"issues":issues}
