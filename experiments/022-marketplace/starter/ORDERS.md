# Partner API

plan(shop, bps) replaces the rate for FUTURE orders only. 0..10000 basis
points inclusive. Missing plan means 250. sale(shop, order, seller, day,
gross) accepts one positive sale per (shop,order), initial rev=0. Never
reopen an order, even when net gross becomes zero. Business day is an
opaque string fixed on sale.

correct(shop, order, rev, refunded) supplies an authoritative cumulative
refund snapshot in [0,original gross]. Only a strictly newer revision of
an existing order wins. Revisions may skip, decrease the refund, or change
nothing except version. Invalid requests never claim a revision. Sale fee
is recomputed on remaining gross using the original rate, nearest cent,
ties up. No rounding per adjustment. Do not change seller or business day.

get(shop, order) returns null for unknown or exactly the order fields in
legacy.py. Each envelope includes id and those same fields, no other keys.
Existing v1 orders have their original bps. Upgrades may encounter v1
wallet and reporting rows with no pending envelope. Never resend historical
orders on startup. Legacy consumers used rev=0 and stored the sale snapshot.
