import asyncio
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Replayer
from flows import Fulfillment

root=Path(__file__).resolve().parent
evidence=root/"artifacts"
evidence.mkdir(exist_ok=True)

async def wait_file(path,proc,timeout=25):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        if proc.poll() is not None:
            raise RuntimeError(f"worker exited: {proc.returncode}")
        if path.exists():
            return
        await asyncio.sleep(.05)
    raise TimeoutError(str(path))

async def scenario(client,name,mode,crashes,permanent=False):
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        with sqlite3.connect(folder/"provider.db") as c:
            c.execute("CREATE TABLE reservations(order_id TEXT PRIMARY KEY,state TEXT)")
            unique=" UNIQUE" if mode=="safe" else ""
            c.execute(f"CREATE TABLE shipments(id INTEGER PRIMARY KEY,order_id TEXT NOT NULL{unique})")
        queue="lab-015-"+name
        target=client.service_client.config.target_host
        worker=None
        killed=0
        log=(evidence/(name+".worker.log")).open("w")
        async def start():
            p=subprocess.Popen([sys.executable,str(root/"worker.py"),str(folder),target,queue,mode,
                                str(crashes),"1" if permanent else "0"],stdout=log,stderr=subprocess.STDOUT)
            try:
                await wait_file(folder/f"ready-{p.pid}",p)
            except BaseException:
                p.kill();p.wait();raise
            return p
        try:
            worker=await start()
            handle=await client.start_workflow(Fulfillment.run,name,id="fulfillment-"+name,task_queue=queue)
            await handle.signal(Fulfillment.approve)
            for attempt in range(1,crashes+1):
                await wait_file(folder/f"committed-{attempt}",worker)
                assert int((folder/f"committed-{attempt}").read_text())==worker.pid
                with sqlite3.connect(folder/"provider.db") as c:
                    assert c.execute("SELECT COUNT(*) FROM shipments").fetchone()[0]>=1
                worker.kill();worker.wait(timeout=5);killed+=1
                assert worker.returncode != 0
                worker=await start()
            outcome=await asyncio.wait_for(handle.result(),timeout=35)
            history=await handle.fetch_history()
            await Replayer(workflows=[Fulfillment]).replay_workflow(history)
            (evidence/(name+".history.json")).write_text(history.to_json())
            with sqlite3.connect(folder/"provider.db") as c:
                holds=c.execute("SELECT order_id,state FROM reservations").fetchall()
                shipments=c.execute("SELECT order_id FROM shipments").fetchall()
            assert holds==[(name,"released" if permanent else "shipped")]
            assert all(x==(name,) for x in shipments)
            assert outcome==("compensated" if permanent else "shipped")
            expected=0 if permanent else 1
            assert len(shipments)==(1+crashes if mode=="naive" and not permanent else expected)
            attempts=[e.activity_task_started_event_attributes.attempt for e in history.events
                      if e.HasField("activity_task_started_event_attributes")]
            assert max(attempts)>=crashes+1
            return {"case":name,"mode":mode,"workerKills":killed,"result":outcome,
                    "shipments":len(shipments),"expectedShipments":expected,"safe":len(shipments)==expected,
                    "historyEvents":len(history.events),"maxActivityAttempt":max(attempts),"replayPassed":True}
        finally:
            if worker is not None and worker.poll() is None:
                worker.kill();worker.wait(timeout=5)
            log.close()

async def main():
    env=await WorkflowEnvironment.start_local(dev_server_existing_path=os.environ["TEMPORAL_BIN"])
    async with env:
        plans=[("clean","safe",0,False),("naive-crash","naive",1,False),
               ("safe-crash","safe",1,False),("safe-repeat","safe",2,False),
               ("compensation","safe",0,True)]
        rows=[await scenario(env.client,*p) for p in plans]
    assert [x["safe"] for x in rows]==[True,False,True,True,True]
    print("RESULT "+json.dumps({"id":"015","sdk":version("temporalio"),"server":"Temporal CLI 1.3.0 local dev server","rows":rows}))

if __name__=="__main__":
    asyncio.run(main())

