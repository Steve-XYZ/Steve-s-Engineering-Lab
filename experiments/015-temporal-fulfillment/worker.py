import asyncio
import os
import sqlite3
import sys
from pathlib import Path
from temporalio import activity
from temporalio.client import Client
from temporalio.exceptions import ApplicationError
from temporalio.worker import Worker
from flows import Fulfillment

root = Path(sys.argv[1])
target = sys.argv[2]
queue = sys.argv[3]
mode = sys.argv[4]
crash_count = int(sys.argv[5])
permanent_failure = sys.argv[6] == "1"

def db():
    conn = sqlite3.connect(root/"provider.db",timeout=3)
    conn.execute("PRAGMA synchronous=FULL")
    return conn

@activity.defn(name="reserve")
async def reserve(order: str) -> str:
    with db() as c:
        c.execute("INSERT OR IGNORE INTO reservations VALUES (?, 'held')",(order,))
    return "held"

@activity.defn(name="ship")
async def ship(order: str) -> str:
    if permanent_failure:
        raise ApplicationError("warehouse rejected shipment",non_retryable=True)
    with db() as c:
        if mode == "safe":
            c.execute("INSERT OR IGNORE INTO shipments (order_id) VALUES (?)",(order,))
        else:
            c.execute("INSERT INTO shipments (order_id) VALUES (?)",(order,))
    attempt = activity.info().attempt
    # The marker is written only after the provider's transaction commits.
    if attempt <= crash_count:
        (root/f"committed-{attempt}").write_text(str(os.getpid()))
        await asyncio.sleep(60)
    return "carrier-accepted"

@activity.defn(name="complete")
async def complete(order: str) -> str:
    with db() as c:
        c.execute("UPDATE reservations SET state='shipped' WHERE order_id=?",(order,))
    return "shipped"

@activity.defn(name="release")
async def release(order: str) -> str:
    with db() as c:
        c.execute("UPDATE reservations SET state='released' WHERE order_id=?",(order,))
    return "released"

async def main():
    client=await Client.connect(target)
    async with Worker(client,task_queue=queue,workflows=[Fulfillment],
                      activities=[reserve,ship,complete,release]):
        (root/f"ready-{os.getpid()}").write_text("ready")
        await asyncio.Event().wait()

if __name__=="__main__":
    asyncio.run(main())

