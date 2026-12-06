import asyncio
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time

from temporalio import activity
from temporalio.client import Client
from temporalio.exceptions import ApplicationError
from temporalio.worker import Worker
from flows import OrderFlow
from client import action

folder,target,queue,inventory,carrier,mode=sys.argv[1:]
folder=Path(folder)

def invoke(command,order):
    tenant,id,qty=order["tenant"],order["id"],order["qty"]
    headers={"traceparent":order["traceparent"],"X-Lab-Source":"workflow"}
    if command=="dispatch" and mode in ("detached","compound"):
        headers.pop("traceparent")
    r=action(carrier if command=="dispatch" else inventory,tenant,id,qty,command,headers)
    if r.status_code==503:
        raise ApplicationError("transient response")
    if command=="reserve" and r.status_code==409 and r.json().get("error")=="insufficient":
        return "insufficient"
    if command=="dispatch" and r.status_code==422:
        return "rejected"
    expected=201 if command in ("reserve","dispatch") else 200
    if r.status_code!=expected:
        raise ApplicationError(f"unexpected HTTP {r.status_code}",non_retryable=True)
    if command=="dispatch" and mode in ("worker-crash","duplicate-carrier","compound") and activity.info().attempt==1:
        # Carrier has already committed and responded, but the Activity has
        # not returned to Temporal. The controller kills this process.
        (folder/"carrier-committed").write_text(str(os.getpid()))
        time.sleep(60)
    return "ok"

@activity.defn(name="reserve")
def reserve(order: dict) -> str:
    return invoke("reserve",order)
@activity.defn(name="dispatch")
def dispatch(order: dict) -> str:
    return invoke("dispatch",order)
@activity.defn(name="ship")
def ship(order: dict) -> str:
    return invoke("ship",order)
@activity.defn(name="release")
def release(order: dict) -> str:
    return invoke("release",order)

async def main():
    client=await Client.connect(target)
    with ThreadPoolExecutor(max_workers=6) as pool:
        async with Worker(client,task_queue=queue,workflows=[OrderFlow],
            activities=[reserve,dispatch,ship,release],activity_executor=pool):
            (folder/f"ready-{os.getpid()}").write_text("ready")
            await asyncio.Event().wait()

if __name__=="__main__":
    asyncio.run(main())
