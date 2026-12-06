import asyncio
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
from urllib.request import Request, urlopen

from temporalio import activity
from temporalio.client import Client
from temporalio.worker import Worker

from flows import Fulfillment, Order
import store


async def main():
    target, queue, carrier_url, mode, barrier = sys.argv[1:]
    dsn = os.environ["LAB_INVENTORY_DSN"]
    folder = Path(barrier)

    def request_carrier(order: Order, key: str) -> str:
        request = Request(
            carrier_url,
            json.dumps({**asdict(order), "idempotency_key": key}).encode(),
            {"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=3) as response:
            outcome = json.load(response)["outcome"]
        if outcome not in ("accepted", "rejected"):
            raise ValueError(f"unexpected carrier outcome: {outcome}")
        return outcome

    @activity.defn
    async def reserve(order: Order) -> str:
        if mode == "missing-intent":
            return "held"
        if mode == "early-dispatch":
            await asyncio.to_thread(request_carrier, order, store.order_key(order))
        return await asyncio.to_thread(store.reserve, dsn, order)

    @activity.defn
    async def dispatch(order: Order) -> str:
        key = await asyncio.to_thread(store.claim_intent, dsn, order)
        if key is None:
            return "blocked"
        attempt = activity.info().attempt
        if mode == "unstable-key":
            key = f"{key}:attempt-{attempt}"
        outcome = await asyncio.to_thread(request_carrier, order, key)
        if mode in ("crash", "unstable-key") and attempt == 1:
            # The carrier sent its response after commit. Hold the activity before Temporal acknowledgement.
            (folder / f"committed-{os.getpid()}").touch()
            await asyncio.Event().wait()
        return outcome

    @activity.defn
    async def ship(order: Order) -> str:
        return await asyncio.to_thread(store.settle, dsn, order, "shipped")

    @activity.defn
    async def release(order: Order) -> str:
        return await asyncio.to_thread(store.settle, dsn, order, "released")

    client = await Client.connect(target)
    async with Worker(
        client,
        task_queue=queue,
        workflows=[Fulfillment],
        activities=[reserve, dispatch, ship, release],
    ):
        (folder / f"ready-{os.getpid()}").touch()
        await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
