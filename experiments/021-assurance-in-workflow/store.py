from contextlib import closing, contextmanager

import psycopg2

from flows import Order


INVENTORY = """
CREATE TABLE stock (
    tenant int PRIMARY KEY,
    available int NOT NULL CHECK (available >= 0),
    held int NOT NULL CHECK (held >= 0),
    shipped int NOT NULL CHECK (shipped >= 0)
);
CREATE TABLE reservations (
    tenant int REFERENCES stock,
    order_id int,
    quantity int NOT NULL CHECK (quantity > 0),
    state text NOT NULL CHECK (state IN ('held', 'pending', 'shipped', 'released')),
    PRIMARY KEY (tenant, order_id)
);
CREATE TABLE dispatch_intents (
    tenant int,
    order_id int,
    idempotency_key text NOT NULL,
    PRIMARY KEY (tenant, order_id),
    UNIQUE (tenant, idempotency_key),
    FOREIGN KEY (tenant, order_id) REFERENCES reservations
);
INSERT INTO stock VALUES (0, 5, 0, 0);
"""
CARRIER = """
CREATE TABLE receipts (
    sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant int NOT NULL,
    idempotency_key text NOT NULL,
    order_id int NOT NULL,
    quantity int NOT NULL CHECK (quantity > 0),
    outcome text NOT NULL CHECK (outcome IN ('accepted', 'rejected')),
    reservation_seen text,
    UNIQUE (tenant, idempotency_key)
);
CREATE TABLE dispatch_calls (
    sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant int NOT NULL,
    idempotency_key text NOT NULL,
    FOREIGN KEY (tenant, idempotency_key) REFERENCES receipts (tenant, idempotency_key)
);
"""


@contextmanager
def transaction(dsn: str):
    with closing(psycopg2.connect(dsn, connect_timeout=3, options="-c statement_timeout=4000")) as connection:
        with connection, connection.cursor() as cursor:
            yield cursor


def order_key(order: Order) -> str:
    return f"fulfillment:{order.order_id}"


def reserve(dsn: str, order: Order) -> str:
    if order.quantity <= 0:
        raise ValueError("reservation quantity must be positive")
    with transaction(dsn) as cursor:
        cursor.execute("SELECT available FROM stock WHERE tenant = %s FOR UPDATE", (order.tenant,))
        stock = cursor.fetchone()
        if stock is None:
            raise ValueError("unknown tenant")
        cursor.execute(
            "SELECT quantity FROM reservations WHERE tenant = %s AND order_id = %s",
            (order.tenant, order.order_id),
        )
        previous = cursor.fetchone()
        if previous is not None:
            if previous != (order.quantity,):
                raise ValueError("reservation quantity conflicts with the original request")
            return "held"
        if stock[0] < order.quantity:
            return "insufficient"
        cursor.execute(
            "UPDATE stock SET available = available - %s, held = held + %s WHERE tenant = %s",
            (order.quantity, order.quantity, order.tenant),
        )
        cursor.execute(
            "INSERT INTO reservations VALUES (%s, %s, %s, 'held')",
            (order.tenant, order.order_id, order.quantity),
        )
        cursor.execute(
            "INSERT INTO dispatch_intents VALUES (%s, %s, %s)",
            (order.tenant, order.order_id, order_key(order)),
        )
        return "held"


def claim_intent(dsn: str, order: Order) -> str | None:
    with transaction(dsn) as cursor:
        cursor.execute(
            """
            SELECT i.idempotency_key
            FROM dispatch_intents i JOIN reservations r USING (tenant, order_id)
            WHERE r.tenant = %s AND r.order_id = %s AND r.quantity = %s
                AND r.state IN ('held', 'pending')
            FOR UPDATE OF r
            """,
            (order.tenant, order.order_id, order.quantity),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        cursor.execute(
            "UPDATE reservations SET state = 'pending' WHERE tenant = %s AND order_id = %s",
            (order.tenant, order.order_id),
        )
        return row[0]


def settle(dsn: str, order: Order, state: str) -> str:
    with transaction(dsn) as cursor:
        cursor.execute("SELECT tenant FROM stock WHERE tenant = %s FOR UPDATE", (order.tenant,))
        cursor.execute(
            "SELECT state, quantity FROM reservations WHERE tenant = %s AND order_id = %s",
            (order.tenant, order.order_id),
        )
        reservation = cursor.fetchone()
        if reservation == (state, order.quantity):
            return state
        if reservation != ("pending", order.quantity):
            raise ValueError(f"cannot settle reservation as {state}: {reservation}")
        quantity = order.quantity
        restock = quantity if state == "released" else 0
        cursor.execute(
            """
            UPDATE stock SET held = held - %s, available = available + %s, shipped = shipped + %s
            WHERE tenant = %s
            """,
            (quantity, restock, quantity - restock, order.tenant),
        )
        cursor.execute(
            "UPDATE reservations SET state = %s WHERE tenant = %s AND order_id = %s",
            (state, order.tenant, order.order_id),
        )
    return state
