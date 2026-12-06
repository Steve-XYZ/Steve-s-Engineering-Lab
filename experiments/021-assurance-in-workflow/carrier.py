from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread

from store import transaction


def record_receipt(inventory: str, carrier: str, data: dict, outcome: str) -> str | None:
    tenant, order_id, quantity = (data[field] for field in ("tenant", "order_id", "quantity"))
    key = data["idempotency_key"]
    # Observe the reservation through a separate connection before the carrier transaction.
    with transaction(inventory) as cursor:
        cursor.execute(
            """
            SELECT r.state FROM reservations r JOIN dispatch_intents i USING (tenant, order_id)
            WHERE r.tenant = %s AND r.order_id = %s AND r.quantity = %s
            """,
            (tenant, order_id, quantity),
        )
        reservation = cursor.fetchone()
    with transaction(carrier) as cursor:
        cursor.execute(
            """
            INSERT INTO receipts (tenant, idempotency_key, order_id, quantity, outcome, reservation_seen)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (tenant, idempotency_key) DO NOTHING
            """,
            (tenant, key, order_id, quantity, outcome, reservation[0] if reservation else None),
        )
        cursor.execute(
            "SELECT order_id, quantity, outcome FROM receipts WHERE tenant = %s AND idempotency_key = %s",
            (tenant, key),
        )
        first_order, first_quantity, first_outcome = cursor.fetchone()
        if (first_order, first_quantity) != (order_id, quantity):
            return None
        cursor.execute(
            "INSERT INTO dispatch_calls (tenant, idempotency_key) VALUES (%s, %s)", (tenant, key),
        )
        return first_outcome


@contextmanager
def serve(inventory: str, carrier: str, case: str):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/dispatch":
                self.send_error(404)
                return
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            outcome = record_receipt(
                inventory, carrier, data, "rejected" if case == "rejection" else "accepted",
            )
            if outcome is None:
                self.send_error(409, "idempotency key payload conflict")
                return
            if case == "unknown":
                self.send_error(503, "carrier response unavailable")
                return
            response = json.dumps({"outcome": outcome}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/dispatch"
        finally:
            server.shutdown()
            thread.join()
