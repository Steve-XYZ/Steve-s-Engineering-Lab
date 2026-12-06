import argparse
import asyncio
from contextlib import contextmanager, closing
from dataclasses import asdict, dataclass
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import secrets
import signal
import subprocess
import sys
import tempfile
import time

import psycopg2
from psycopg2.extensions import make_dsn
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Replayer

import carrier
from flows import Fulfillment, Order
from store import CARRIER, INVENTORY, transaction


ROOT = Path(__file__).resolve().parent
POSTGRES = "postgres:16.6-alpine"
ORDER = Order(tenant=0, order_id=42, quantity=2)


@dataclass(frozen=True)
class Case:
    name: str
    outcome: str
    dispatch_attempt: int = 1
    kill: bool = False
    violations: tuple[str, ...] = ()


CASES = (
    Case("clean", "shipped"),
    Case("crash", "shipped", dispatch_attempt=2, kill=True),
    Case("unstable-key", "shipped", dispatch_attempt=2, kill=True, violations=("duplicate shipment",)),
    Case("early-dispatch", "shipped", violations=("shipment before committed reservation",)),
    Case("missing-intent", "blocked"),
    Case("unknown", "pending", dispatch_attempt=3),
    Case("rejection", "released"),
)


@contextmanager
def postgres(artifact: Path):
    env = {**os.environ, "POSTGRES_PASSWORD": secrets.token_hex(16)}

    def docker(*args):
        return subprocess.check_output(["docker", *args], text=True, env=env, timeout=90).strip()

    container = docker("run", "--rm", "-d", "-p", "127.0.0.1::5432", "-e", "POSTGRES_PASSWORD", POSTGRES)
    try:
        port = docker("port", container, "5432/tcp").rsplit(":", 1)[1]
        dsn = make_dsn(host="127.0.0.1", port=port, user="postgres", password=env["POSTGRES_PASSWORD"])
        until = time.monotonic() + 25
        while True:
            try:
                connection = psycopg2.connect(dsn, dbname="postgres", connect_timeout=2)
                break
            except psycopg2.OperationalError:
                if time.monotonic() >= until:
                    raise
                time.sleep(0.2)
        with closing(connection), connection.cursor() as cursor:
            connection.autocommit = True
            cursor.execute("CREATE DATABASE inventory")
            cursor.execute("CREATE DATABASE carrier")
            cursor.execute("SHOW server_version")
            server_version = cursor.fetchone()[0]
        inventory, receipt_db = (make_dsn(dsn, dbname=name) for name in ("inventory", "carrier"))
        for target, schema in ((inventory, INVENTORY), (receipt_db, CARRIER)):
            with transaction(target) as cursor:
                cursor.execute(schema)
        image = json.loads(docker("image", "inspect", POSTGRES))[0]["RepoDigests"]
        yield inventory, receipt_db, {"version": server_version, "image": image}
    finally:
        try:
            with (artifact / "postgres.log").open("w") as log:
                subprocess.run(["docker", "logs", container], stdout=log, stderr=subprocess.STDOUT, timeout=5)
        finally:
            docker("stop", "--time", "2", container)


def reset(inventory: str, receipt_db: str):
    with transaction(inventory) as cursor:
        cursor.execute("TRUNCATE dispatch_intents, reservations")
        cursor.execute("UPDATE stock SET available = 5, held = 0, shipped = 0")
    with transaction(receipt_db) as cursor:
        cursor.execute("TRUNCATE dispatch_calls, receipts RESTART IDENTITY")


def snapshot(inventory: str, receipt_db: str) -> dict:
    with transaction(inventory) as cursor:
        cursor.execute("SELECT available, held, shipped FROM stock WHERE tenant = 0")
        stock = cursor.fetchone()
        cursor.execute("SELECT tenant, order_id, quantity, state FROM reservations ORDER BY tenant, order_id")
        reservations = cursor.fetchall()
        cursor.execute("SELECT tenant, order_id, idempotency_key FROM dispatch_intents ORDER BY tenant, order_id")
        intents = cursor.fetchall()
    with transaction(receipt_db) as cursor:
        cursor.execute(
            """
            SELECT tenant, order_id, quantity, idempotency_key, outcome, reservation_seen
            FROM receipts ORDER BY sequence
            """
        )
        receipts = [
            dict(zip(("tenant", "order_id", "quantity", "key", "outcome", "reservation_seen"), row))
            for row in cursor.fetchall()
        ]
        cursor.execute("SELECT idempotency_key FROM dispatch_calls ORDER BY sequence")
        calls = [key for key, in cursor.fetchall()]
    return {"stock": stock, "reservations": reservations, "intents": intents, "receipts": receipts, "calls": calls}


def release_violations(state: dict) -> tuple[str, ...]:
    accepted = [row for row in state["receipts"] if row["outcome"] == "accepted"]
    violations = []
    if len(accepted) > 1:
        violations.append("duplicate shipment")
    if any(row["reservation_seen"] not in ("held", "pending") for row in accepted):
        violations.append("shipment before committed reservation")
    return tuple(violations)


def dispatch_events(history):
    events = history.events
    scheduled = next(
        event.event_id for event in events
        if event.HasField("activity_task_scheduled_event_attributes")
        and event.activity_task_scheduled_event_attributes.activity_type.name == "dispatch"
    )
    attempts = [
        event.activity_task_started_event_attributes.attempt for event in events
        if event.HasField("activity_task_started_event_attributes")
        and event.activity_task_started_event_attributes.scheduled_event_id == scheduled
    ]
    completed = any(
        event.HasField("activity_task_completed_event_attributes")
        and event.activity_task_completed_event_attributes.scheduled_event_id == scheduled
        for event in events
    )
    return attempts, completed


async def wait_for_marker(folder: Path, label: str, worker):
    marker = folder / f"{label}-{worker.pid}"
    async with asyncio.timeout(15):
        while not marker.exists():
            if worker.poll() is not None:
                raise RuntimeError(f"worker {worker.pid} exited with {worker.returncode} awaiting {label}")
            await asyncio.sleep(0.05)


def stop(worker):
    if worker is not None and worker.poll() is None:
        worker.kill()
        worker.wait(timeout=5)


async def run_case(client, inventory, receipt_db, case, artifact):
    started = time.monotonic()
    artifact.mkdir()
    reset(inventory, receipt_db)
    queue = f"round-four-{case.name}"
    worker = None
    boundary = None
    recovery_start = None
    target = client.service_client.config.target_host
    with tempfile.TemporaryDirectory() as folder, carrier.serve(inventory, receipt_db, case.name) as url:
        with (artifact / "worker.log").open("w") as log:
            def launch():
                return subprocess.Popen(
                    [sys.executable, str(ROOT / "worker.py"), target, queue, url, case.name, folder],
                    env={**os.environ, "LAB_INVENTORY_DSN": inventory},
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )

            try:
                worker = launch()
                await wait_for_marker(Path(folder), "ready", worker)
                handle = await client.start_workflow(Fulfillment.run, ORDER, id=queue, task_queue=queue)
                if case.kill:
                    await wait_for_marker(Path(folder), "committed", worker)
                    boundary = snapshot(inventory, receipt_db)
                    assert boundary["stock"] == (3, 2, 0), boundary
                    assert boundary["reservations"] == [(0, 42, 2, "pending")], boundary
                    assert len(boundary["receipts"]) == 1, boundary
                    assert boundary["receipts"][0]["outcome"] == "accepted", boundary
                    assert len(boundary["calls"]) == 1, boundary
                    assert not release_violations(boundary), boundary
                    stop(worker)
                    assert worker.returncode == -signal.SIGKILL, worker.returncode
                    recovery_start = time.monotonic()
                    before_retry = await handle.fetch_history()
                    (artifact / "before-retry.history.json").write_text(before_retry.to_json())
                    (artifact / "before-retry.snapshot.json").write_text(json.dumps(boundary, indent=2) + "\n")
                    assert not dispatch_events(before_retry)[1], "dispatch was acknowledged before the crash"
                    worker = launch()
                    await wait_for_marker(Path(folder), "ready", worker)

                outcome = await asyncio.wait_for(handle.result(), timeout=30)
                recovery = round(time.monotonic() - recovery_start, 3) if recovery_start is not None else None
                history = await handle.fetch_history()
                (artifact / "history.json").write_text(history.to_json())
                await Replayer(workflows=[Fulfillment]).replay_workflow(history)
                final = snapshot(inventory, receipt_db)
            finally:
                stop(worker)

    attempts, completed = dispatch_events(history)
    row = {
        "case": case.name,
        "outcome": outcome,
        "dispatch_attempts": attempts,
        "dispatch_acknowledged": completed,
        "worker_kills": int(case.kill),
        "recovery_seconds": recovery,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "replay": True,
        "violations": release_violations(final),
        "before_retry": boundary,
        "final": final,
    }
    (artifact / "result.json").write_text(json.dumps(row, indent=2) + "\n")
    assert outcome == case.outcome, row
    assert max(attempts) == case.dispatch_attempt, row
    assert completed == (case.outcome != "pending"), row
    assert row["violations"] == case.violations, row
    if case.outcome == "blocked":
        assert final == {"stock": (5, 0, 0), "reservations": [], "intents": [], "receipts": [], "calls": []}, row
    else:
        assert final["reservations"] == [(0, 42, 2, case.outcome)], row
        assert final["intents"] == [(0, 42, "fulfillment:42")], row
        expected_stock = {"shipped": (3, 0, 2), "pending": (3, 2, 0), "released": (5, 0, 0)}
        assert final["stock"] == expected_stock[case.outcome], row
        carrier_outcome = "rejected" if case.outcome == "released" else "accepted"
        assert [receipt["outcome"] for receipt in final["receipts"]] == [carrier_outcome] * (
            2 if case.name == "unstable-key" else 1
        ), row
        assert all(
            (receipt["tenant"], receipt["order_id"], receipt["quantity"]) == (0, 42, 2)
            for receipt in final["receipts"]
        ), row
        if case.name == "unstable-key":
            assert final["calls"] == ["fulfillment:42:attempt-1", "fulfillment:42:attempt-2"], row
        else:
            call_count = case.dispatch_attempt + (case.name == "early-dispatch")
            assert final["calls"] == ["fulfillment:42"] * call_count, row
    if case.name == "crash":
        assert final["receipts"] == boundary["receipts"], row
    return row


async def main(artifact: Path):
    temporal = os.environ["TEMPORAL_BIN"]
    with postgres(artifact) as (inventory, receipt_db, server):
        env = await WorkflowEnvironment.start_local(dev_server_existing_path=temporal)
        async with env:
            rows = []
            for case in CASES:
                row = await run_case(env.client, inventory, receipt_db, case, artifact / case.name)
                rows.append(row)
                print(case.name, row["outcome"], row["dispatch_attempts"], row["violations"], flush=True)
    by_name = {row["case"]: row["final"] for row in rows}
    clean, early = by_name["clean"], by_name["early-dispatch"]
    for key in ("stock", "reservations", "intents"):
        assert clean[key] == early[key], key
    assert [{k: v for k, v in row.items() if k != "reservation_seen"} for row in clean["receipts"]] == [
        {k: v for k, v in row.items() if k != "reservation_seen"} for row in early["receipts"]
    ]
    report = {
        "experiment": "021",
        "input": asdict(ORDER),
        "host": f"{platform.system()} {platform.machine()}",
        "python": platform.python_version(),
        "postgres": server,
        "temporal_cli": subprocess.check_output([temporal, "--version"], text=True, timeout=5).strip(),
        "temporal_sdk": version("temporalio"),
        "psycopg2": version("psycopg2-binary"),
        "cases": rows,
    }
    path = artifact / "summary.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Evidence saved to {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the PostgreSQL and Temporal fulfillment release check.")
    parser.add_argument("--artifacts", type=Path, default=ROOT / "artifacts")
    args = parser.parse_args()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    asyncio.run(main(Path(tempfile.mkdtemp(prefix="release-check-", dir=args.artifacts))))
