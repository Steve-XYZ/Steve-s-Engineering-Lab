"""Immutable v1 DDL; also the field order of an order snapshot."""
FIELDS = "shop order seller day gross bps rev refunded".split()
TABLE = """CREATE TABLE IF NOT EXISTS current(
shop TEXT, "order" TEXT, seller TEXT, day TEXT, gross INTEGER,
bps INTEGER, rev INTEGER, refunded INTEGER, PRIMARY KEY(shop,"order"));"""
SCHEMA = {
    "orders": TABLE + """
        CREATE TABLE IF NOT EXISTS plans(shop TEXT PRIMARY KEY,bps INTEGER);
        CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY AUTOINCREMENT,body TEXT);
    """,
    "wallet": TABLE + """
        CREATE TABLE IF NOT EXISTS payments(shop TEXT,request TEXT,seller TEXT,
        amount INTEGER,ok INTEGER, PRIMARY KEY(shop,request));
    """,
    "reports": TABLE,
}
