import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

AMOUNT=37
KEY="charge-job-1"
POINTS=["before_provider","before_provider_commit","after_provider_commit",
        "before_local_charge_commit","after_local_charge_commit",
        "before_done_commit","after_done_commit"]
def connect(path):
    conn=sqlite3.connect(path,timeout=3)
    conn.execute("PRAGMA synchronous=FULL")
    return conn
def init(root,mode):
    with connect(root/"workflow.db") as db:
        db.execute("CREATE TABLE jobs (key TEXT PRIMARY KEY, state TEXT NOT NULL, receipt INTEGER)")
        db.execute("INSERT INTO jobs VALUES (?, 'pending', NULL)",(KEY,))
    with connect(root/"provider.db") as db:
        unique=" UNIQUE" if mode=="safe" else ""
        db.execute(f"CREATE TABLE charges (receipt INTEGER PRIMARY KEY, key TEXT NOT NULL{unique}, amount INTEGER NOT NULL)")
def worker(root,mode,crash):
    def point(name):
        if crash==name:
            os._exit(73)
    local=connect(root/"workflow.db")
    provider=connect(root/"provider.db")
    state,receipt=local.execute("SELECT state,receipt FROM jobs WHERE key=?",(KEY,)).fetchone()
    if state=="pending":
        point("before_provider")
        provider.execute("BEGIN IMMEDIATE")
        if mode=="safe":
            provider.execute("INSERT OR IGNORE INTO charges (key,amount) VALUES (?,?)",(KEY,AMOUNT))
            receipt,amount=provider.execute("SELECT receipt,amount FROM charges WHERE key=?",(KEY,)).fetchone()
            assert amount==AMOUNT
        else:
            receipt=provider.execute("INSERT INTO charges (key,amount) VALUES (?,?)",(KEY,AMOUNT)).lastrowid
        point("before_provider_commit")
        provider.commit()
        point("after_provider_commit")
        local.execute("BEGIN IMMEDIATE")
        local.execute("UPDATE jobs SET state='charged', receipt=? WHERE key=?",(receipt,KEY))
        point("before_local_charge_commit")
        local.commit()
        point("after_local_charge_commit")
        state="charged"
    if state=="charged":
        local.execute("BEGIN IMMEDIATE")
        local.execute("UPDATE jobs SET state='done' WHERE key=?",(KEY,))
        point("before_done_commit")
        local.commit()
        point("after_done_commit")
    local.close();provider.close()
def invoke(root,mode,crash):
    p=subprocess.run([sys.executable,__file__,"--worker",str(root),mode,crash],
                     capture_output=True,text=True,timeout=10)
    expected=73 if crash!="none" else 0
    assert p.returncode==expected,(p.returncode,expected,p.stdout,p.stderr)
def case(mode,points):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        init(root,mode)
        for crash in points:
            invoke(root,mode,crash)
        invoke(root,mode,"none")
        invoke(root,mode,"none")
        with connect(root/"workflow.db") as local, connect(root/"provider.db") as provider:
            state,receipt=local.execute("SELECT state,receipt FROM jobs").fetchone()
            charges=provider.execute("SELECT receipt,amount FROM charges ORDER BY receipt").fetchall()
        assert state=="done" and any(r==receipt for r,_ in charges)
        return {"points":points,"charges":len(charges),"total":sum(a for _,a in charges),
                "safe":len(charges)==1 and charges[0][1]==AMOUNT,"state":state}
def main():
    plans=[[]]+[[p] for p in POINTS]+[["after_provider_commit"]*3]
    a=[case("naive",p) for p in plans]
    b=[case("safe",p) for p in plans]
    assert a[0]["safe"] and all(x["safe"] for x in b)
    assert any(not x["safe"] for x in a)
    print("EVIDENCE "+json.dumps({"naive":a,"safe":b}))
    print("RESULT "+json.dumps({"id":"013","plans":len(plans),"crashPoints":len(POINTS),
      "naiveFailures":sum(not x["safe"] for x in a),"safeFailures":sum(not x["safe"] for x in b),
      "naiveFailedPlans":[x for x in a if not x["safe"]],"expectedCharge":AMOUNT}))
if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--worker":
        worker(Path(sys.argv[2]),sys.argv[3],sys.argv[4])
    else:
        main()

