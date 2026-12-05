import json
import logging
import sys
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs

import requests
from opentelemetry import trace
from opentelemetry.trace import SpanKind,Status,StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import SimpleLogRecordProcessor
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter

role=sys.argv[1]
ready=Path(sys.argv[2])
downstream=int(sys.argv[3])
endpoint=sys.argv[4]
resource=Resource.create({"service.name":"lab-"+role,"service.instance.id":"lab-"+role})
traces=TracerProvider(resource=resource)
traces.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(endpoint=endpoint+"/v1/traces",timeout=5)))
trace.set_tracer_provider(traces)
tracer=traces.get_tracer("lab-round2")
logs=LoggerProvider(resource=resource)
logs.add_log_record_processor(SimpleLogRecordProcessor(OTLPLogExporter(endpoint=endpoint+"/v1/logs",timeout=5)))
logger=logging.getLogger("lab-"+role)
logger.addHandler(LoggingHandler(level=logging.INFO,logger_provider=logs))
logger.setLevel(logging.INFO)
logger.propagate=False
prop=TraceContextTextMapPropagator()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def do_GET(self):
        params=parse_qs(urlparse(self.path).query)
        case=params["case"][0]
        attempt=int(params.get("attempt",["1"])[0])
        headers={k.lower():v for k,v in self.headers.items()}
        parent=prop.extract(headers)
        prefix={"checkout":"checkout","inventory":"stock-check","carrier":"dispatch"}[role]
        name=f"{prefix}-{case}"+(f"-attempt{attempt}" if role=="carrier" else "")
        with tracer.start_as_current_span(name,context=parent,kind=SpanKind.SERVER) as span:
            span.set_attribute("lab.case",case)
            span.set_attribute("lab.role",role)
            span.set_attribute("lab.attempt",attempt)
            status=200
            local_error=False
            if role=="carrier":
                if case in ("carrier-failed","broken-context") or (case=="retry" and attempt==1):
                    status=503;local_error=True
                if case=="slow-carrier":
                    time.sleep(.16)
            elif role=="inventory" and case=="inventory-failed":
                status=503;local_error=True
            else:
                carrier={}
                if not (role=="inventory" and case=="broken-context"):
                    prop.inject(carrier)
                url=f"http://127.0.0.1:{downstream}/work"
                response=requests.get(url,params={"case":case,"attempt":1},headers=carrier,timeout=5)
                status=response.status_code
                if role=="inventory" and case=="retry" and status==503:
                    status=requests.get(url,params={"case":case,"attempt":2},headers=carrier,timeout=5).status_code
            span.set_attribute("lab.local_error",local_error)
            span.set_attribute("http.status_code",status)
            span.set_status(Status(StatusCode.ERROR if status>=400 else StatusCode.OK))
            message=f"lab-{role}:{case}:attempt{attempt}:"+("error" if status>=400 else "ok")
            logger.log(logging.ERROR if status>=400 else logging.INFO,message)
            result={"traceId":format(span.get_span_context().trace_id,"032x"),"status":status}
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())

with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
    ready.write_text(str(server.server_port))
    server.serve_forever(poll_interval=.1)

