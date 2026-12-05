import json
import logging
import sqlite3
import sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import SimpleLogRecordProcessor
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter

role, folder, mode, case, endpoint = sys.argv[1:]
folder = Path(folder)
db_path = folder / (role + ".db")
resource = Resource.create({"service.name": "integrated-" + role, "service.instance.id": case + "-" + role})
traces = TracerProvider(resource=resource)
traces.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(endpoint=endpoint+"/v1/traces", timeout=5)))
trace.set_tracer_provider(traces)
tracer = traces.get_tracer("integrated")
logs = LoggerProvider(resource=resource)
logs.add_log_record_processor(SimpleLogRecordProcessor(OTLPLogExporter(endpoint=endpoint+"/v1/logs",timeout=5)))
logger = logging.getLogger(role)
logger.addHandler(LoggingHandler(level=logging.INFO,logger_provider=logs))
logger.setLevel(logging.INFO)
logger.propagate=False
prop=TraceContextTextMapPropagator()

def connect():
    c=sqlite3.connect(db_path,timeout=5)
    c.execute("PRAGMA synchronous=FULL")
    return c

def reset():
    with connect() as c:
        if role=="inventory":
            c.executescript("""
                CREATE TABLE IF NOT EXISTS stock(tenant INTEGER PRIMARY KEY,available INTEGER,held INTEGER,shipped INTEGER);
                CREATE TABLE IF NOT EXISTS orders(tenant INTEGER,id INTEGER,qty INTEGER,phase TEXT,PRIMARY KEY(tenant,id));
                CREATE TABLE IF NOT EXISTS journal(seq INTEGER PRIMARY KEY,tenant INTEGER,id INTEGER,action TEXT,qty INTEGER);
                DELETE FROM stock; DELETE FROM orders; DELETE FROM journal;
                INSERT INTO stock VALUES(0,5,0,0),(1,7,0,0);
            """)
        else:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS shipments(seq INTEGER PRIMARY KEY,tenant INTEGER,id INTEGER,qty INTEGER);
                CREATE TABLE IF NOT EXISTS attempts(tenant INTEGER,id INTEGER,PRIMARY KEY(tenant,id));
                DELETE FROM shipments; DELETE FROM attempts;
            """)

def inventory_get(tenant):
    if tenant==2 and mode=="tenant-leak":
        tenant=0
    with connect() as c:
        row=c.execute("SELECT available,held,shipped FROM stock WHERE tenant=?",(tenant,)).fetchone()
    if row is None:
        return 404,{"error":"not_found"}
    a,h,s=row
    if mode=="wrong-units":
        a*=1000
    return 200,{"available":a,"stock":{"available":a,"unit":"piece"},"held":h,"shipped":s}

def inventory_post(tenant,body,action,source):
    id,qty=body["id"],body["quantity"]
    if type(id) is not int or type(qty) is not int or id<0 or qty<=0:
        return 400,{"error":"invalid"}
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        stock=c.execute("SELECT available,held,shipped FROM stock WHERE tenant=?",(tenant,)).fetchone()
        if stock is None:
            return 404,{"error":"not_found"}
        c.execute("INSERT INTO journal(tenant,id,action,qty) VALUES(?,?,?,?)",(tenant,id,action,qty))
        attempt=c.execute("SELECT COUNT(*) FROM journal WHERE tenant=? AND id=? AND action=?",(tenant,id,action)).fetchone()[0]
        order=c.execute("SELECT qty,phase FROM orders WHERE tenant=? AND id=?",(tenant,id)).fetchone()
        if action=="reserve":
            if order is not None:
                if order!=(qty,"held"):
                    return 409,{"error":"conflict"}
                if mode in ("duplicate-reserve","compound"):
                    c.execute("UPDATE stock SET available=available-?,held=held+? WHERE tenant=?",(qty,qty,tenant))
            elif stock[0]<qty:
                return 409,{"error":"insufficient"}
            else:
                c.execute("UPDATE stock SET available=available-?,held=held+? WHERE tenant=?",(qty,qty,tenant))
                c.execute("INSERT INTO orders VALUES(?,?,?,'held')",(tenant,id,qty))
            if source=="workflow" and attempt==1 and mode in ("reserve-retry","duplicate-reserve","compound"):
                # Commit happened; the HTTP response is transient failure.
                return 503,{"error":"response_lost"}
            return 201,{"reservationId":id,"quantity":qty}
        target="shipped" if action=="ship" else "released"
        if order==(qty,target):
            return 200,{"phase":target}
        if order!=(qty,"held") or stock[1]<qty:
            return 409,{"error":"conflict"}
        if action=="ship":
            if mode!="lost-ship":
                c.execute("UPDATE stock SET held=held-?,shipped=shipped+? WHERE tenant=?",(qty,qty,tenant))
        else:
            c.execute("UPDATE stock SET held=held-?,available=available+? WHERE tenant=?",(qty,qty,tenant))
        c.execute("UPDATE orders SET phase=? WHERE tenant=? AND id=?",(target,tenant,id))
        return 200,{"phase":target}

def carrier_post(tenant,body):
    id,qty=body["id"],body["quantity"]
    if tenant not in (0,1) or type(id) is not int or type(qty) is not int or qty<=0:
        return 400,{"error":"invalid"}
    if mode=="reject-carrier":
        return 422,{"error":"rejected"}
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        prior=c.execute("SELECT 1 FROM attempts WHERE tenant=? AND id=?",(tenant,id)).fetchone()
        c.execute("INSERT OR IGNORE INTO attempts VALUES(?,?)",(tenant,id))
        if mode=="carrier-retry" and prior is None:
            return 503,{"error":"transient"}
        shipped=c.execute("SELECT qty FROM shipments WHERE tenant=? AND id=?",(tenant,id)).fetchone()
        if shipped is not None and shipped[0]!=qty:
            return 409,{"error":"conflict"}
        if shipped is None or mode in ("duplicate-carrier","compound"):
            c.execute("INSERT INTO shipments(tenant,id,qty) VALUES(?,?,?)",(tenant,id,qty))
        return 201,{"shipmentId":id,"quantity":qty}

reset()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length","0"))))
    def respond(self,status,data):
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    def do_GET(self):
        self.route("GET")
    def do_POST(self):
        if self.path=="/_pact/state":
            body=self.body()
            assert body["state"]=="initial stock"
            reset()
            return self.respond(200,{})
        self.route("POST")
    def route(self,method):
        parent=prop.extract({k.lower():v for k,v in self.headers.items()})
        with tracer.start_as_current_span(role+" "+method+" "+self.path,context=parent,kind=SpanKind.SERVER) as span:
            span.set_attribute("lab.case",case)
            span.set_attribute("lab.role",role)
            span.set_attribute("lab.path",self.path)
            span.set_attribute("lab.source",self.headers.get("X-Lab-Source","pact"))
            tenant=int(self.headers.get("X-Tenant","-1"))
            span.set_attribute("lab.tenant",tenant)
            try:
                if role=="inventory" and method=="GET" and self.path=="/stock":
                    status,data=inventory_get(tenant)
                elif role=="inventory" and method=="POST" and self.path in ("/reserve","/ship","/release"):
                    body=self.body()
                    span.set_attribute("lab.order",body["id"])
                    status,data=inventory_post(tenant,body,self.path[1:],self.headers.get("X-Lab-Source","pact"))
                elif role=="carrier" and method=="POST" and self.path=="/dispatch":
                    body=self.body()
                    span.set_attribute("lab.order",body["id"])
                    status,data=carrier_post(tenant,body)
                else:
                    status,data=404,{"error":"not_found"}
            except Exception as e:
                logger.exception("unexpected service error")
                status,data=500,{"error":"internal"}
            span.set_attribute("http.status_code",status)
            span.set_status(Status(StatusCode.ERROR if status>=400 else StatusCode.OK))
            logger.log(logging.ERROR if status>=400 else logging.INFO,
                       f"{case} {role} {method} {self.path} {status}")
        self.respond(status,data)

with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
    (folder/(role+".port")).write_text(str(server.server_port))
    server.serve_forever(poll_interval=.1)
