"""Run trusted local submissions in child processes. No external services."""
from contextlib import contextmanager
import json
from pathlib import Path
import select
import sqlite3
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parent


class Worker:
    def __init__(self, path, root, service):
        self.proc = subprocess.Popen([sys.executable, "-EB", "-u", "runtime.py", root, service],
                                     cwd=path, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True)

    def send(self, action, **kw):
        self.proc.stdin.write(json.dumps([action, kw]) + "\n")
        self.proc.stdin.flush()

    def receive(self):
        if not select.select([self.proc.stdout], [], [], 8)[0]:
            raise TimeoutError("service timeout")
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError(self.proc.stderr.read().splitlines()[-1:])
        return json.loads(line)

    def __call__(self, action, **kw):
        self.send(action, **kw)
        return self.receive()

    def close(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.communicate()


class Lab:
    def __init__(self, path, root):
        self.path, self.root = path, root
        self.workers = {}

    def worker(self, name):
        if name not in self.workers:
            self.workers[name] = Worker(self.path, self.root, name.split(":")[0])
        return self.workers[name]

    def restart(self):
        for worker in self.workers.values():
            worker.close()
        self.workers.clear()

    def __call__(self, service, action, **kw):
        return self.worker(service)(action, **kw)

    def sale(self, oid="a", amount=400, owner="m", day="d", shop="s"):
        return self("orders", "sale", shop=shop, order=oid, gross=amount, seller=owner, day=day)

    def correct(self, rev, n, oid="a", shop="s"):
        return self("orders", "correct", shop=shop, order=oid, rev=rev, refunded=n)

    def plan(self, n, shop="s"):
        return self("orders", "plan", shop=shop, bps=n)

    def pay(self, req, n, owner="m", shop="s"):
        return self("wallet", "pay", shop=shop, seller=owner, request=req, amount=n)

    def bal(self, owner="m", shop="s"):
        return self("wallet", "balance", shop=shop, seller=owner)

    def daily(self, day="d", shop="s"):
        return self("reports", "daily", shop=shop, day=day)

    def pending(self):
        return self("orders", "pending")

    def drain(self, stop=None):
        worker = self.worker("relay")
        worker.send("drain", stop=stop)
        if stop:
            assert worker.proc.wait(timeout=8) == 73
            self.restart()
        else:
            assert worker.receive() is None

    def seed(self):
        from starter.legacy import SCHEMA
        row = ("s", "a", "m", "d", 400, 250, 0, 0)
        for service, schema in SCHEMA.items():
            db = sqlite3.connect(self.root / (service + ".db"))
            with db:
                db.executescript(schema)
                db.execute("INSERT INTO current VALUES (?,?,?,?,?,?,?,?)", row)
                if service == "wallet":
                    db.executemany("INSERT INTO payments VALUES (?,?,?,?,?)",
                                   [("s","old","m",100,1), ("s","denied","m",10,0)])
                if service == "orders":
                    db.execute("INSERT INTO plans VALUES ('s',5000)")
            db.close()


@contextmanager
def workspace(arm):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        path = root / "code"
        path.mkdir()
        for file in (BASE / "starter").glob("*.py"):
            src = BASE / "submissions" / arm / file.name
            (path / file.name).write_bytes((src if src.exists() else file).read_bytes())
        lab = Lab(path, root)
        try:
            yield lab
        finally:
            lab.restart()
