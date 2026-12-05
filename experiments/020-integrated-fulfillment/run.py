import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests
from temporalio.client import Client, WorkflowFailureError
from temporalio.worker import Replayer
from temporalio.api.enums.v1 import EventType

from flows import OrderFlow
from contracts import generate, verify
from oracle import snapshot, model_check, reconcile
from client import read_stock
from telemetry import tracer, trace_headers, ready, inspect, screenshot

ROOT=Path(__file__).resolve().parent
ART=ROOT/"artifacts"
ART.mkdir(exist_ok=True)
# Same scenarios, outcomes and expected detections are frozen before execution.
# Tuple: mode, orders (tenant,id,qty), review, expected outcomes, HTTP activity calls,
# expected failed checks (Pact, Lean replay, reconciliation, trace continuity).
PLANS=[
 ("clean",[(0,1,2)],"approve",["shipped"],3,[]),
 ("contention",[(0,1,4),(0,2,4),(1,1,6)],"approve",["insufficient","shipped","shipped"],7,[]),
 ("declined",[(0,1,2)],"decline",["declined"],0,[]),
 ("reject-carrier",[(0,1,2)],"approve",["compensated"],3,[]),
 ("carrier-retry",[(0,1,2)],"approve",["shipped"],4,[]),
 ("reserve-retry",[(0,1,2)],"approve",["shipped"],4,[]),
 ("worker-crash",[(0,1,2)],"approve",["shipped"],4,[]),
 ("server-restart",[(0,1,2)],"approve",["shipped"],3,[]),
 ("duplicate-reserve",[(0,1,2)],"approve",["shipped"],4,["lean","reconciliation"]),
 ("duplicate-carrier",[(0,1,2)],"approve",["shipped"],4,["reconciliation"]),
 ("wrong-units",[(0,1,2)],"approve",["shipped"],3,["pact"]),
 ("tenant-leak",[(0,1,2)],"approve",["shipped"],3,["pact"]),
 ("lost-ship",[(0,1,2)],"approve",["shipped"],3,["lean","reconciliation"]),
 ("detached",[(0,1,2)],"approve",["shipped"],3,["telemetry"]),
 ("compound",[(0,1,2)],"approve",["shipped"],5,["lean","reconciliation","telemetry"]),
]
FAULTS={p[0] for p in PLANS if p[-1]}

def stop(p):
    if p is None: return
    if p.poll() is None:
        p.kill()
        p.wait(timeout=10)

async def wait_file(path,p,timeout=30):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if p.poll() is not None:
            raise RuntimeError(f"process exited {p.returncode}: {p.args}")
        if path.exists() and path.read_text().strip():
            return path.read_text().strip()
        await asyncio.sleep(.05)
    raise TimeoutError(str(path))

def spawn(argv,log):
    with log.open("a") as out:
        return subprocess.Popen(argv,stdout=out,stderr=subprocess.STDOUT)

class Server:
    def __init__(self,folder):
        self.folder=folder
        with socket.socket() as s:
            s.bind(("127.0.0.1",0)); self.port=s.getsockname()[1]
        self.target=f"127.0.0.1:{self.port}"
        self.proc=None
    async def start(self):
        self.proc=spawn([os.environ["TEMPORAL_BIN"],"server","start-dev","--ip","127.0.0.1",
            "--port",str(self.port),"--headless","--db-filename",str(self.folder/"temporal.db")],
            ART/"temporal-server.log")
        end=time.monotonic()+35
        while time.monotonic()<end:
            if self.proc.poll() is not None:
                raise RuntimeError("Temporal server exited")
            try:
                client=await asyncio.wait_for(Client.connect(self.target),timeout=3)
                return client
            except (RuntimeError,asyncio.TimeoutError):
                await asyncio.sleep(.25)
        raise TimeoutError("Temporal server failed to become ready")
    def stop(self):
        stop(self.proc)
        self.proc=None

async def run_case(server,client,plan,contracts):
    case,orders,review,expected,call_count,expected_failed=plan
    art=ART/case;art.mkdir(exist_ok=True)
    processes=[]
    worker=None
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        try:
            urls={}
            for role in ["inventory","carrier"]:
                p=spawn([sys.executable,str(ROOT/"service.py"),role,str(folder),case,case,
                    os.environ.get("ASPIRE_OTLP_URL","http://127.0.0.1:4318")],art/(role+".log"))
                processes.append(p)
                port=await wait_file(folder/(role+".port"),p)
                urls[role]="http://127.0.0.1:"+port
            # Verify actual provider before any scenario writes, then reset once.
            pacts=await asyncio.to_thread(verify,contracts,urls["inventory"])
            requests.post(urls["inventory"]+"/_pact/state",json={"state":"initial stock"},timeout=4).raise_for_status()
            assert not snapshot(folder)["orders"] and not snapshot(folder)["journal"]
            portal=read_stock(urls["inventory"],0)
            smoke_http=portal.status_code==200
            queue="integrated-"+case
            async def start_worker():
                p=spawn([sys.executable,str(ROOT/"worker.py"),str(folder),server.target,queue,
                    urls["inventory"],urls["carrier"],case],art/"worker.log")
                try:
                    await wait_file(folder/f"ready-{p.pid}",p)
                    return p
                except BaseException:
                    stop(p);raise
            worker=await start_worker()
            histories=[]
            with tracer.start_as_current_span("fulfillment "+case) as span:
                span.set_attribute("lab.case",case)
                span.set_attribute("lab.source","controller")
                tid=f"{span.get_span_context().trace_id:032x}"
                sid=f"{span.get_span_context().span_id:016x}"
                headers=trace_headers(span)
                handles=[]
                for tenant,id,qty in orders:
                    data={"tenant":tenant,"id":id,"qty":qty,"traceparent":headers["traceparent"]}
                    h=await client.start_workflow(OrderFlow.run,data,id=f"order-{case}-{tenant}-{id}",task_queue=queue)
                    handles.append(h)
                restart_verified=False
                killed_workers=0
                if case=="server-restart":
                    h=handles[0]
                    until=time.monotonic()+20
                    while True:
                        pre=await h.fetch_history()
                        if any(e.event_type==EventType.EVENT_TYPE_WORKFLOW_TASK_COMPLETED for e in pre.events):
                            break
                        if time.monotonic()>until:
                            raise TimeoutError("approval wait not persisted")
                        await asyncio.sleep(.1)
                    old_run=h.result_run_id
                    old_events=[(e.event_id,e.event_type) for e in pre.events]
                    (art/"before-server-restart.json").write_text(pre.to_json())
                    stop(worker);worker=None
                    server.stop()
                    assert (server.folder/"temporal.db").stat().st_size>0
                    client=await server.start()
                    h=client.get_workflow_handle(h.id,run_id=old_run)
                    after=await h.fetch_history()
                    assert [(e.event_id,e.event_type) for e in after.events][:len(old_events)]==old_events
                    assert h.result_run_id==old_run
                    handles=[h]
                    worker=await start_worker()
                    restart_verified=True
                await asyncio.gather(*(h.signal(OrderFlow.review,review) for h in handles))
                if case in ("worker-crash","duplicate-carrier","compound"):
                    committed=await wait_file(folder/"carrier-committed",worker)
                    assert int(committed)==worker.pid and len(snapshot(folder)["shipments"])==1
                    stop(worker);worker=None;killed_workers=1
                    worker=await start_worker()
                outcomes=await asyncio.wait_for(asyncio.gather(*(h.result() for h in handles)),timeout=45)
                for h in handles:
                    history=await h.fetch_history()
                    await Replayer(workflows=[OrderFlow]).replay_workflow(history)
                    (art/(h.id+".history.json")).write_text(history.to_json())
                    histories.append(history)
                span.set_attribute("lab.outcomes",",".join(sorted(outcomes)))
            assert sorted(outcomes)==expected,(case,outcomes,expected)
            state=snapshot(folder)
            (art/"state.json").write_text(json.dumps(state,indent=2))
            model=await asyncio.to_thread(model_check,state,art)
            rec=reconcile(state)
            tel=await asyncio.to_thread(inspect,case,tid,sid,call_count,art)
            checks={"pact":all(x["passed"] for x in pacts.values()),"lean":model["passed"],
                    "reconciliation":rec["passed"],"telemetry":tel["passed"]}
            found=sorted(k for k,v in checks.items() if not v)
            row={"case":case,"fault":case in FAULTS,"smokePassed":smoke_http and sorted(outcomes)==expected,
                 "outcomes":sorted(outcomes),"workflowHistories":len(histories),"historyReplayPassed":True,
                 "workerKills":killed_workers,"serverRestartVerified":restart_verified,
                 "checks":checks,"detectedBy":found,"expectedDetection":sorted(expected_failed),
                 "pact":pacts,"model":model,"reconciliation":rec,"telemetry":tel,"state":state}
            (art/"result.json").write_text(json.dumps(row,indent=2))
            assert found==sorted(expected_failed),(case,found,expected_failed,row)
            if case=="clean":
                await asyncio.to_thread(screenshot,tid,art)
            if case=="contention":
                assert len(state["orders"])==2 and len(state["shipments"])==2
                assert state["stock"]==[(0,1,0,4),(1,1,0,6)]
            if case=="declined":
                assert not state["orders"] and not state["shipments"] and not state["journal"]
            if case=="reject-carrier":
                assert state["orders"]==[(0,1,"released",2)] and not state["shipments"]
            if case=="worker-crash":
                assert len(state["shipments"])==1
            print("CASE "+json.dumps({"case":case,"checks":checks,"smokePassed":row["smokePassed"],"outcomes":outcomes,
                  "restart":restart_verified,"workerKills":killed_workers}),flush=True)
            return client,row
        finally:
            stop(worker)
            for p in reversed(processes):
                stop(p)

async def main():
    ready()
    contracts=generate(ART/"contracts")
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        server=Server(Path(d))
        try:
            client=await server.start()
            for plan in PLANS:
                client,row=await run_case(server,client,plan,contracts)
                rows.append(row)
        finally:
            server.stop()
    result={"id":"020","scenarios":len(rows),"faultScenarios":len(FAULTS),
        "cleanControls":len(rows)-len(FAULTS),
        "smokeDetected":sum(not x["smokePassed"] for x in rows if x["fault"]),
        "combinedDetected":sum(bool(x["detectedBy"]) for x in rows if x["fault"]),
        "cleanFalsePositives":sum(bool(x["detectedBy"]) for x in rows if not x["fault"]),
        "workflowHistories":sum(x["workflowHistories"] for x in rows),
        "workerKills":sum(x["workerKills"] for x in rows),
        "serverRestarts":sum(x["serverRestartVerified"] for x in rows),
        "checks":{k:sum(not x["checks"][k] for x in rows if x["fault"]) for k in ["pact","lean","reconciliation","telemetry"]},
        "rows":rows}
    assert result["combinedDetected"]==len(FAULTS) and result["cleanFalsePositives"]==0
    (ART/"results.json").write_text(json.dumps(result,indent=2))
    # Compact measurements in CI logs; full journals, SQL state, histories,
    # diagnostics and telemetry are separately retained.
    summary={**result,"rows":[{k:x[k] for k in ["case","fault","smokePassed","outcomes","workflowHistories",
      "historyReplayPassed","workerKills","serverRestartVerified","checks","detectedBy","expectedDetection","reconciliation","telemetry"]}
      for x in rows]}
    print("RESULT "+json.dumps(summary),flush=True)

if __name__=="__main__":
    asyncio.run(main())
