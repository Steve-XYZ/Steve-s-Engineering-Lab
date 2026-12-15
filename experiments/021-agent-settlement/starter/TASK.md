Repair settlement.py for an in-memory payment simulator. Keep the public API and
dictionary shapes. Only valid input types occur. A fresh Book starts empty.
Provider callbacks may arrive in any order. prepare(event) returns a zero-argument
commit callable. The dispatcher may prepare many events and invoke their commits
in any order, repeatedly after lost replies. Calls are serial, even if outstanding
lifetimes overlap. prepare must have no effect. Every commit returns a bool.

Event = (shop, delivery, payment, kind, cents). A delivery ID is unique within a
shop. The first commit of a delivery consumes the ID even on rejection. Any repeat
(including changed payload) returns False and changes nothing. Different shops are
independent, even with identical IDs. Decide using state at commit time.
Only a positive 'capture' up to and including the shop's configured limit can open
a payment. Default limit 1000 cents. Never reopen a payment, even when fully
refunded. Only a positive 'refund' at most the remaining gross amount can reduce
an existing payment. Reject everything else. Return True only on acceptance.

gross[(shop,payment)] holds remaining gross including zero after closure.
balance[shop] is the sum over that shop's payments of remaining gross minus
a fee of 2.5% of that payment's remaining gross rounded to the nearest cent
(half up, exact integers). Keep zero balances. No entries for rejected payments.
seen holds (shop,delivery) pairs. Do not change the caller's limits dictionary.
Use Python standard library only. Run smoke.py. Add your own checks to checks.py.
