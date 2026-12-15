"""Service entry point. Each request has a fresh DB connection."""
import importlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from contextlib import closing
from legacy import SCHEMA


def call(root, service, action, **payload):
    assert service in SCHEMA
    module = importlib.import_module(service)
    with closing(sqlite3.connect(Path(root) / (service + ".db"), timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA[service])
        with db:
            return module.handle(db, action, **payload)


def drain(root, stop=None):
    import relay

    def emit(service, action, **payload):
        return call(root, service, action, **json.loads(json.dumps(payload)))

    def checkpoint(stage):
        if stop == stage:
            os._exit(73)

    relay.drain(root, emit, checkpoint)


if __name__ == "__main__":
    root, service = sys.argv[1:]
    for line in sys.stdin:
        action, payload = json.loads(line)
        if service == "relay":
            result = drain(root, **payload)
        else:
            result = call(root, service, action, **payload)
        print(json.dumps(result), flush=True)
