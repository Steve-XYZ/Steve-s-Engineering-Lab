import base64
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import requests
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
ART=ROOT/"artifacts"
ART.mkdir(exist_ok=True)
DASH=os.environ.get("ASPIRE_DASHBOARD_URL","http://127.0.0.1:18888")
OTLP=os.environ.get("ASPIRE_OTLP_URL","http://127.0.0.1:4318")
PLAN={
 "clean":(200,3,"none"),
 "inventory-failed":(503,2,"inventory"),
 "carrier-failed":(503,3,"carrier"),
 "slow-carrier":(200,3,"slow-carrier"),
 "broken-context":(503,2,"incomplete"),
 "retry":(200,4,"recovered-carrier"),
}

def attrs(values):
    return {x["key"]:next(iter(x["value"].values())) for x in values}

def ident(value):
    if not value:
        return ""
    if len(value) in (16,32) and all(c in "0123456789abcdefABCDEF" for c in value):
        return value.lower() if int(value,16) else ""
    decoded=base64.b64decode(value)
    return decoded.hex() if any(decoded) else ""

def decode(payload,kind):
    key,scope,item={"spans":("resourceSpans","scopeSpans","spans"),
                    "logs":("resourceLogs","scopeLogs","logRecords")}[kind]
    rows=[]
    for group in payload.get("data",payload).get(key,[]):
        resource=attrs(group["resource"]["attributes"])
        for sg in group[scope]:
            for entry in sg[item]:
                rows.append({**entry,"service":resource["service.name"],
                             "traceId":ident(entry.get("traceId","")),
                             "spanId":ident(entry.get("spanId","")),
                             "parentSpanId":ident(entry.get("parentSpanId","")),
                             "attr":attrs(entry.get("attributes",[]))})
    return rows

def api(kind):
    r=requests.get(DASH+"/api/telemetry/"+kind,params={"limit":200},timeout=4)
    r.raise_for_status()
    return r.json()

def wait_for_api():
    until=time.monotonic()+45
    while time.monotonic()<until:
        try:
            return api("spans")
        except (requests.RequestException,ValueError):
            time.sleep(.3)
    raise TimeoutError("actual Aspire Dashboard telemetry API unavailable")

def start(role,folder,downstream):
    ready=folder/(role+".port")
    log=(ART/(role+".service.log")).open("w")
    proc=subprocess.Popen([sys.executable,str(ROOT/"service.py"),role,str(ready),str(downstream),OTLP],
                          stdout=log,stderr=subprocess.STDOUT)
    log.close()
    until=time.monotonic()+20
    while time.monotonic()<until:
        if proc.poll() is not None:
            raise RuntimeError(f"{role} exited {proc.returncode}")
        if ready.exists() and ready.read_text().strip():
            return proc,int(ready.read_text())
        time.sleep(.05)
    proc.kill();proc.wait()
    raise TimeoutError(role)

def classify(spans,root_status):
    roots=[s for s in spans if not s["parentSpanId"]]
    assert len(roots)==1 and roots[0]["service"]=="lab-checkout"
    ids={s["spanId"] for s in spans}
    assert all(not s["parentSpanId"] or s["parentSpanId"] in ids for s in spans)
    # Aspire's telemetry export represents attributes as strings, including
    # Boolean attributes received over OTLP. Normalize only these two values.
    def local_error(span):
        value=span["attr"]["lab.local_error"]
        if value is True or value=="true":
            return True
        if value is False or value=="false":
            return False
        raise ValueError(f"unexpected local_error attribute: {value!r}")
    assert int(roots[0]["attr"]["http.status_code"])==root_status
    causes=[s["attr"]["lab.role"] for s in spans if local_error(s)]
    if root_status>=400:
        return causes[0] if len(set(causes))==1 else "incomplete"
    if causes:
        return "recovered-"+causes[0]
    carrier=[s for s in spans if s["service"]=="lab-carrier"]
    if any(int(s["endTimeUnixNano"])-int(s["startTimeUnixNano"])>=100_000_000 for s in carrier):
        return "slow-carrier"
    return "none"

def main():
    before=wait_for_api()
    assert not decode(before,"spans"),"use a fresh isolated dashboard"
    processes=[]
    responses={}
    try:
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            port=0
            for role in ["carrier","inventory","checkout"]:
                proc,port=start(role,folder,port)
                processes.append(proc)
            for case,(status,_,_) in PLAN.items():
                r=requests.get(f"http://127.0.0.1:{port}/work",params={"case":case},timeout=10)
                assert r.status_code==status
                responses[case]=r.json()
            # Require both spans AND logs from the actual dashboard API.
            until=time.monotonic()+35
            while True:
                span_payload=api("spans")
                log_payload=api("logs")
                spans=decode(span_payload,"spans")
                log_records=decode(log_payload,"logs")
                if len(spans)>=18 and len(log_records)>=18:
                    break
                if time.monotonic()>=until:
                    raise TimeoutError(f"only {len(spans)} spans and {len(log_records)} logs")
                time.sleep(.25)
            assert len(spans)==18 and len(log_records)==18
            (ART/"dashboard-spans.json").write_text(json.dumps(span_payload,indent=2))
            (ART/"dashboard-logs.json").write_text(json.dumps(log_payload,indent=2))
            assert {(s["traceId"],s["spanId"]) for s in spans}=={(l["traceId"],l["spanId"]) for l in log_records}
            rows=[]
            for case,(status,count,expected) in PLAN.items():
                traceid=responses[case]["traceId"]
                detail=requests.get(DASH+"/api/telemetry/traces/"+traceid,timeout=4)
                detail.raise_for_status()
                visible=decode(detail.json(),"spans")
                assert len(visible)==count,(case,len(visible),count)
                assert all(s["attr"]["lab.case"]==case for s in visible)
                diagnosis=classify(visible,status)
                assert diagnosis==expected,(case,diagnosis,expected)
                rows.append({"case":case,"status":status,"traceId":traceid,
                             "connectedSpans":len(visible),"diagnosis":diagnosis,
                             "expected":expected})
            detached=[s for s in spans if s["attr"]["lab.case"]=="broken-context" and s["service"]=="lab-carrier"]
            assert len(detached)==1 and detached[0]["traceId"]!=responses["broken-context"]["traceId"]
            assert not detached[0]["parentSpanId"]
            # Verify rendering in the dashboard, not merely an HTTP 200 or JSON endpoint.
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
                page=browser.new_page(viewport={"width":1440,"height":1000})
                page.goto(DASH+"/traces/detail/"+responses["carrier-failed"]["traceId"],wait_until="domcontentloaded")
                for label in ["checkout-carrier-failed","stock-check-carrier-failed","dispatch-carrier-failed-attempt1"]:
                    page.get_by_text(label,exact=False).first.wait_for(state="visible",timeout=20000)
                page.screenshot(path=str(ART/"trace-detail.png"),full_page=True)
                page.goto(DASH+"/structuredlogs",wait_until="domcontentloaded")
                page.get_by_text("lab-carrier:carrier-failed:attempt1:error",exact=False).first.wait_for(state="visible",timeout=20000)
                page.screenshot(path=str(ART/"structured-logs.png"),full_page=True)
                browser.close()
            print("RESULT "+json.dumps({"id":"017","dashboardImage":"mcr.microsoft.com/aspire/dashboard:13.6.5",
                "separateServices":3,"requests":len(PLAN),"spans":len(spans),"correlatedLogs":len(log_records),
                "traceDetailRendered":True,"structuredLogsRendered":True,"detachedSpans":len(detached),"rows":rows}))
    finally:
        for proc in reversed(processes):
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill();proc.wait()

if __name__=="__main__":
    main()

