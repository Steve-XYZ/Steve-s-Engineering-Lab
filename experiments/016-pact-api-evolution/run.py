import json
import sqlite3
import tempfile
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import requests
from pact import Pact, Verifier

ROOT=Path(__file__).resolve().parent
ARTIFACTS=ROOT/"artifacts"
ARTIFACTS.mkdir(exist_ok=True)
PROVIDER="Inventory"
WEB="LegacyWeb"
MOBILE="MobileFulfillment"

def get(base,path,tenant):
    return requests.get(base.rstrip("/")+path,headers={"X-Tenant":tenant},timeout=4)

def reserve(base,key="reservation-1"):
    return requests.post(base.rstrip("/")+"/reservations",
        headers={"X-Tenant":"alpha","Idempotency-Key":key},
        json={"sku":"W1","quantity":2},timeout=4)

def web_consumer(base):
    r=get(base,"/stock/W1","alpha")
    assert r.status_code==200
    return r.json()["available"]

def mobile_stock(base):
    r=get(base,"/stock/W1","alpha")
    assert r.status_code==200
    return r.json()["stock"]["available"]

def mobile_reserve(base):
    r=reserve(base)
    assert r.status_code==201
    return r.json()["reservationId"],r.json()["quantity"]

def mobile_missing(base):
    r=get(base,"/stock/W1","beta")
    assert r.status_code==404
    return r.json()["error"]

def generate_pacts():
    web=Pact(WEB,PROVIDER)
    (web.upon_receiving("legacy reads stock").given("alpha has five units")
        .with_request("GET","/stock/W1").with_header("X-Tenant","alpha")
        .will_respond_with(200).with_body({"sku":"W1","available":5},content_type="application/json"))
    with web.serve() as srv:
        assert web_consumer(str(srv.url))==5
    web.write_file(ARTIFACTS)
    mobile=Pact(MOBILE,PROVIDER)
    (mobile.upon_receiving("mobile reads stock").given("alpha has five units")
        .with_request("GET","/stock/W1").with_header("X-Tenant","alpha")
        .will_respond_with(200).with_body({"sku":"W1","stock":{"available":5,"unit":"piece"}},
            content_type="application/json"))
    (mobile.upon_receiving("mobile reserves stock").given("alpha has five units")
        .with_request("POST","/reservations").with_header("X-Tenant","alpha")
        .with_header("Idempotency-Key","reservation-1")
        .with_body({"sku":"W1","quantity":2},content_type="application/json")
        .will_respond_with(201).with_body({"reservationId":"reservation-1","quantity":2},
            content_type="application/json"))
    (mobile.upon_receiving("other tenant cannot see alpha stock").given("alpha has five units")
        .with_request("GET","/stock/W1").with_header("X-Tenant","beta")
        .will_respond_with(404).with_body({"error":"not_found"},content_type="application/json"))
    with mobile.serve() as srv:
        base=str(srv.url)
        assert mobile_stock(base)==5
        assert mobile_reserve(base)==("reservation-1",2)
        assert mobile_missing(base)=="not_found"
    mobile.write_file(ARTIFACTS)
    paths={}
    for p in ARTIFACTS.glob("*.json"):
        data=json.loads(p.read_text())
        if "consumer" in data and "interactions" in data:
            paths[data["consumer"]["name"]]=p
    assert set(paths)=={WEB,MOBILE}
    assert len(json.loads(paths[WEB].read_text())["interactions"])==1
    assert len(json.loads(paths[MOBILE].read_text())["interactions"])==3
    return paths

@contextmanager
def provider(mode):
    with tempfile.TemporaryDirectory() as d:
        database=Path(d)/"stock.db"
        counts={"setup":0,"requests":0}
        def reset():
            with sqlite3.connect(database) as db:
                db.execute("CREATE TABLE IF NOT EXISTS stock (sku TEXT PRIMARY KEY, qty INTEGER)")
                db.execute("CREATE TABLE IF NOT EXISTS reservations (key TEXT PRIMARY KEY, qty INTEGER)")
                db.execute("DELETE FROM stock")
                db.execute("DELETE FROM reservations")
                db.execute("INSERT INTO stock VALUES ('W1',5)")
        reset()
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def respond(self,status,body):
                self.send_response(status)
                self.send_header("Content-Type","application/json")
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())
            def body(self):
                return json.loads(self.rfile.read(int(self.headers.get("Content-Length","0"))))
            def do_GET(self):
                counts["requests"]+=1
                if self.path!="/stock/W1" or (self.headers.get("X-Tenant")!="alpha" and mode!="tenant-leak"):
                    return self.respond(404,{"error":"not_found"})
                with sqlite3.connect(database) as db:
                    qty=db.execute("SELECT qty FROM stock WHERE sku='W1'").fetchone()[0]
                value=qty*1000 if mode=="unit-drift" else qty
                out={"sku":"W1","displayName":"Widget"}
                if mode!="remove-legacy": out["available"]=value
                if mode!="remove-mobile": out["stock"]={"available":value,"unit":"piece"}
                return self.respond(200,out)
            def do_POST(self):
                if self.path=="/_pact/state":
                    body=self.body()
                    assert body["state"]=="alpha has five units",body
                    reset()
                    counts["setup"]+=1
                    return self.respond(200,{})
                counts["requests"]+=1
                if self.path!="/reservations" or self.headers.get("X-Tenant")!="alpha":
                    return self.respond(404,{"error":"not_found"})
                body=self.body()
                key=self.headers.get("Idempotency-Key")
                assert body=={"sku":"W1","quantity":2} and key
                with sqlite3.connect(database) as db:
                    exists=db.execute("SELECT qty FROM reservations WHERE key=?",(key,)).fetchone()
                    if not exists or mode=="duplicate-effect":
                        db.execute("UPDATE stock SET qty=qty-2 WHERE sku='W1'")
                        db.execute("INSERT OR IGNORE INTO reservations VALUES (?,2)",(key,))
                return self.respond(201,{"reservationId":key,"quantity":2})
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            thread=Thread(target=server.serve_forever,kwargs={"poll_interval":.02},daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}",counts,reset
            finally:
                server.shutdown();thread.join(timeout=3)

def verify_one(path,base,counts,interaction_count):
    before=counts.copy()
    verifier=(Verifier(PROVIDER,host="127.0.0.1")
        .add_source(path)
        .add_transport(url=base)
        .state_handler(base+"/_pact/state",body=True))
    error=None
    try:
        verifier.verify()
    except RuntimeError as exc:
        error=str(exc)
    result=verifier.results
    assert isinstance(result,dict),result
    assert counts["setup"]-before["setup"]==interaction_count,counts
    assert counts["requests"]-before["requests"]==interaction_count,counts
    errors=result.get("errors",[])
    if error is not None:
        assert errors,error
        serialized=json.dumps(errors).lower()
        assert any(x in serialized for x in ["mismatch","body","status"]),serialized
        assert "connection refused" not in serialized and "state change request failed" not in serialized,serialized
    else:
        assert not errors,errors
    return {"passed":error is None,"errors":errors}

def run():
    paths=generate_pacts()
    matrix={
        "additive":(True,True,True),
        "remove-legacy":(False,True,None),
        "remove-mobile":(True,False,None),
        "unit-drift":(False,False,None),
        "tenant-leak":(True,False,None),
        "duplicate-effect":(True,True,False),
    }
    rows=[]
    for mode,(web_ok,mobile_ok,sequence_ok) in matrix.items():
        with provider(mode) as (base,counts,reset):
            web=verify_one(paths[WEB],base,counts,1)
            mobile=verify_one(paths[MOBILE],base,counts,3)
            assert (web["passed"],mobile["passed"])==(web_ok,mobile_ok),(mode,web,mobile)
            sequential=None
            if sequence_ok is not None:
                reset()
                first=mobile_reserve(base)
                again=mobile_reserve(base)
                assert first==again
                left=mobile_stock(base)
                sequential={"availableAfterRetries":left,"passed":left==3}
                assert sequential["passed"]==sequence_ok
            rows.append({"provider":mode,"web":web,"mobile":mobile,
                "sequential":sequential,"providerStateCalls":counts["setup"]})
    result={"id":"016","pact":version("pact-python"),"consumers":2,
            "interactions":4,"providerVersions":len(matrix),"rows":rows}
    (ARTIFACTS/"verification-matrix.json").write_text(json.dumps(result,indent=2))
    print("RESULT "+json.dumps(result))

if __name__=="__main__":
    run()

