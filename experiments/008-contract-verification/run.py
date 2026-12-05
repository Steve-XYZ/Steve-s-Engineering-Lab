import argparse
import json
import sqlite3
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.request import urlopen
from urllib.error import HTTPError
from jsonschema import Draft202012Validator

schema={"type":"object","required":["id","balanceMinor","currency"],"properties":{
    "id":{"type":"integer"},"balanceMinor":{"type":"integer","minimum":0},
    "currency":{"const":"USD"}},"additionalProperties":True}
validator=Draft202012Validator(schema)
cases=["clean","additive","rescale","wrong_currency","rename_column",
       "rename_field","amount_string","wrong_amount","negative_amount"]
def setup(conn,backend,fault):
    c=conn.cursor()
    c.execute("DROP TABLE IF EXISTS accounts")
    c.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, minor INTEGER NOT NULL CHECK (minor >= 0))")
    c.execute("INSERT INTO accounts VALUES (1,1250)")
    conn.commit()
    if backend=="sqlite":
        c.execute("BEGIN")
    c.execute("ALTER TABLE accounts ADD COLUMN currency TEXT NOT NULL DEFAULT 'USD'")
    if fault=="rescale":
        c.execute("UPDATE accounts SET minor=12")
    if fault=="wrong_currency":
        c.execute("UPDATE accounts SET currency='EUR'")
    if fault=="rename_column":
        c.execute("ALTER TABLE accounts RENAME COLUMN minor TO renamed")
    conn.commit()
    c.close()

def old_query_ok(conn):
    c=conn.cursor()
    try:
        c.execute("SELECT id,minor FROM accounts ORDER BY id")
        return c.fetchall()==[(1,1250)]
    except Exception:
        conn.rollback()
        return False
    finally:
        c.close()

def call_api(conn,fault):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_GET(self):
            c=conn.cursor()
            try:
                c.execute("SELECT id,minor,currency FROM accounts WHERE id=1")
                row=c.fetchone()
                value={"id":row[0],"balanceMinor":row[1],"currency":row[2]}
                if fault=="additive": value["displayName"]="Account"
                if fault=="rename_field": value["balance"]=value.pop("balanceMinor")
                if fault=="amount_string": value["balanceMinor"]=str(value["balanceMinor"])
                if fault=="wrong_amount": value["balanceMinor"]+=1
                if fault=="negative_amount": value["balanceMinor"]=-1
                status=200
            except Exception:
                conn.rollback()
                value={"error":"query failed"}
                status=500
            finally:
                c.close()
            self.send_response(status)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(json.dumps(value).encode())
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        thread=Thread(target=server.serve_forever,kwargs={"poll_interval":0.01},daemon=True)
        thread.start()
        try:
            try:
                with urlopen(f"http://127.0.0.1:{server.server_port}/account/1",timeout=3) as response:
                    return response.status,json.load(response)
            except HTTPError as e:
                return e.code,json.load(e)
        finally:
            server.shutdown()
            thread.join(timeout=3)

def run(backend,connect):
    results=[]
    for fault in cases:
        conn=connect()
        try:
            setup(conn,backend,fault)
            old_ok=old_query_ok(conn)
            status,data=call_api(conn,fault)
            errors=[e.message for e in validator.iter_errors(data)]
            smoke=status==200
            semantic=data.get("id")==1 and data.get("balanceMinor")==1250 and data.get("currency")=="USD"
            contract=smoke and old_ok and not errors and semantic
            clean=fault in ["clean","additive"]
            assert contract==clean,(fault,status,data,old_ok,errors)
            results.append({"case":fault,"clean":clean,"smokePassed":smoke,"contractPassed":contract,
                            "oldQueryPassed":old_ok,"schemaErrors":errors,"semanticPassed":semantic})
        finally:
            conn.close()
    bad=[r for r in results if not r["clean"]]
    print("RESULT "+json.dumps({"id":"008-"+backend,"faults":len(bad),
      "smokeDetected":sum(not r["smokePassed"] for r in bad),
      "contractDetected":sum(not r["contractPassed"] for r in bad),
      "cleanFalsePositives":sum(not r["contractPassed"] for r in results if r["clean"]),"cases":results}))

parser=argparse.ArgumentParser()
parser.add_argument("--db",choices=["sqlite","postgres"],required=True)
args=parser.parse_args()
if args.db=="sqlite":
    run("sqlite",lambda:sqlite3.connect(":memory:",check_same_thread=False))
else:
    from testcontainers.postgres import PostgresContainer
    import psycopg2
    with PostgresContainer("postgres:16.6-alpine") as pg:
        url=pg.get_connection_url().replace("postgresql+psycopg2://","postgresql://")
        run("postgres",lambda:psycopg2.connect(url))

