import json
from pathlib import Path
from pact import Pact, Verifier
from client import read_stock, action

def generate(folder):
    folder.mkdir(exist_ok=True)
    p=Pact("OrderPortal","IntegratedInventory")
    (p.upon_receiving("portal sees available stock").given("initial stock")
      .with_request("GET","/stock").with_header("X-Tenant","0")
      .will_respond_with(200).with_body({"available":5},content_type="application/json"))
    with p.serve() as srv:
        r=read_stock(str(srv.url),0)
        assert r.status_code==200 and r.json()["available"]==5
    p.write_file(folder)
    m=Pact("FulfillmentWorker","IntegratedInventory")
    (m.upon_receiving("worker sees isolated stock").given("initial stock")
      .with_request("GET","/stock").with_header("X-Tenant","1")
      .will_respond_with(200).with_body({"stock":{"available":7,"unit":"piece"}},content_type="application/json"))
    (m.upon_receiving("unknown tenant cannot read stock").given("initial stock")
      .with_request("GET","/stock").with_header("X-Tenant","2")
      .will_respond_with(404).with_body({"error":"not_found"},content_type="application/json"))
    (m.upon_receiving("reserve inventory").given("initial stock")
      .with_request("POST","/reserve").with_header("X-Tenant","0")
      .with_body({"id":1,"quantity":2},content_type="application/json")
      .will_respond_with(201).with_body({"reservationId":1,"quantity":2},content_type="application/json"))
    with m.serve() as srv:
        url=str(srv.url)
        r=read_stock(url,1)
        assert r.status_code==200 and r.json()["stock"]["available"]==7
        assert read_stock(url,2).status_code==404
        r=action(url,0,1,2,"reserve")
        assert r.status_code==201 and r.json()=={"reservationId":1,"quantity":2}
    m.write_file(folder)
    files={}
    for path in folder.glob("*.json"):
        data=json.loads(path.read_text())
        files[data["consumer"]["name"]]=path
    assert set(files)=={"OrderPortal","FulfillmentWorker"}
    return files

def verify(files,base):
    rows={}
    for name,path in files.items():
        verifier=(Verifier("IntegratedInventory",host="127.0.0.1")
                  .add_source(path).add_transport(url=base)
                  .state_handler(base+"/_pact/state",body=True))
        failed=False
        try:
            verifier.verify()
        except RuntimeError:
            failed=True
        errors=verifier.results.get("errors",[])
        if failed:
            assert errors
            desc=json.dumps(errors).lower()
            assert any(x in desc for x in ["mismatch","body","status"])
            assert "connection refused" not in desc and "state change request failed" not in desc
        else:
            assert not errors
        rows[name]={"passed":not failed,"errors":errors}
    return rows
