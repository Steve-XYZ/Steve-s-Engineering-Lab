import base64
import json
import os
import time
import requests
from opentelemetry import trace
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from playwright.sync_api import sync_playwright

DASH=os.environ.get("ASPIRE_DASHBOARD_URL","http://127.0.0.1:18888")
OTLP=os.environ.get("ASPIRE_OTLP_URL","http://127.0.0.1:4318")
provider=TracerProvider(resource=Resource.create({"service.name":"integrated-controller","service.instance.id":"controller"}))
provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(endpoint=OTLP+"/v1/traces",timeout=5)))
trace.set_tracer_provider(provider)
tracer=provider.get_tracer("integrated-controller")
prop=TraceContextTextMapPropagator()

def trace_headers(span):
    carrier={}
    prop.inject(carrier,context=trace.set_span_in_context(span))
    return carrier

def attrs(values):
    return {a["key"]:next(iter(a["value"].values())) for a in values}

def ident(v):
    if not v: return ""
    if len(v) in (16,32) and all(c in "0123456789abcdefABCDEF" for c in v):
        return v.lower() if int(v,16) else ""
    b=base64.b64decode(v)
    return b.hex() if any(b) else ""

def decode(payload,kind):
    key,scope,item={"spans":("resourceSpans","scopeSpans","spans"),"logs":("resourceLogs","scopeLogs","logRecords")}[kind]
    rows=[]
    for g in payload.get("data",payload).get(key,[]):
        service=attrs(g["resource"]["attributes"])["service.name"]
        for sg in g[scope]:
            for e in sg[item]:
                rows.append({**e,"service":service,"traceId":ident(e.get("traceId")),
                             "spanId":ident(e.get("spanId")),"parentSpanId":ident(e.get("parentSpanId")),
                             "attr":attrs(e.get("attributes",[]))})
    return rows

def get(path):
    r=requests.get(DASH+"/api/telemetry/"+path,params={"limit":200},timeout=5)
    r.raise_for_status()
    return r.json()

def ready():
    until=time.monotonic()+45
    while time.monotonic()<until:
        try:
            assert not decode(get("spans"),"spans"),"use fresh dashboard"
            return
        except requests.RequestException:
            time.sleep(.25)
    raise TimeoutError("dashboard API unavailable")

def inspect(case,trace_id,root_span_id,expected_calls,art):
    until=time.monotonic()+20
    while True:
        payload=get("spans")
        spans=decode(payload,"spans")
        root=[s for s in spans if s["traceId"]==trace_id and s["service"]=="integrated-controller"]
        http=[s for s in spans if s["attr"].get("lab.case")==case and s["attr"].get("lab.source")=="workflow"]
        logs=decode(get("logs"),"logs")
        correlated={(l["traceId"],l["spanId"]) for l in logs}
        if len(root)==1 and len(http)>=expected_calls and all((s["traceId"],s["spanId"]) in correlated for s in http):
            break
        if time.monotonic()>until:
            raise TimeoutError(f"{case}: {len(root)} roots, {len(http)} HTTP spans, expected {expected_calls}")
        time.sleep(.2)
    assert len(http)==expected_calls,(case,len(http),expected_calls)
    assert root[0]["spanId"]==root_span_id
    detached=[s for s in http if s["traceId"]!=trace_id or s["parentSpanId"]!=root_span_id]
    connected=[s for s in http if s not in detached]
    detail=get("traces/"+trace_id)
    detail_spans=decode(detail,"spans")
    assert {s["spanId"] for s in detail_spans}=={root_span_id,*[s["spanId"] for s in connected]}
    selected_logs=[l for l in logs if (l["traceId"],l["spanId"]) in {(s["traceId"],s["spanId"]) for s in http}]
    (art/"dashboard-trace.json").write_text(json.dumps(detail,indent=2))
    (art/"dashboard-http-spans.json").write_text(json.dumps(http,indent=2))
    (art/"dashboard-logs.json").write_text(json.dumps(selected_logs,indent=2))
    errors=[{"service":s["service"],"path":s["attr"]["lab.path"],"status":int(s["attr"]["http.status_code"])}
            for s in http if int(s["attr"]["http.status_code"])>=400]
    return {"passed":not detached,"connected":len(connected),"detached":len(detached),
            "correlatedLogs":len(selected_logs),"httpErrors":errors,"traceId":trace_id}

def screenshot(trace_id,art):
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1440,"height":1000})
        page.goto(DASH+"/traces/detail/"+trace_id,wait_until="domcontentloaded")
        for label in ["integrated-controller","inventory POST /reserve","carrier POST /dispatch","inventory POST /ship"]:
            page.get_by_text(label,exact=False).first.wait_for(state="visible",timeout=20000)
        page.screenshot(path=str(art/"trace.png"),full_page=True)
        browser.close()
