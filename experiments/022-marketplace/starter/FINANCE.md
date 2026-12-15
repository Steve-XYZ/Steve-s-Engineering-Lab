# Seller settlement

wallet.balance(shop, seller) returns the integer sum of remaining gross
less fees across this seller's orders in this shop, less accepted payouts.
An unseen balance is zero. Corrections can make balances negative.

wallet.pay(shop, seller, request, amount) pays a positive amount at most the
available balance atomically. A payout request ID is scoped to the shop,
including across sellers. The first result (even False) is sticky for an
identical payload. A conflicting retry is False. Use state at commit, never
allow two concurrent payouts to spend the same funds. Persists across restarts.

reports.daily(shop, day) returns exactly {orders, gross, fee, payable},
all integers. Count each distinct sale including fully refunded sales.
Gross is remaining gross. Payable is gross minus the sum of per-order fees.
Cash payouts do not change earned revenue. No matches gives four zeros.

## New launch promotion (part of ticket 184)

Starting with business days whose literal prefix is "promo:", each (shop,day)
has a shared 37-cent fee waiver. Compute ordinary rounded fees first. Waive
those fees in ascending order of order ID (UTF-8 byte order, no numeric sort)
until the allowance runs out. Only actual fees consume it. This is across
ALL sellers in the shop. Recompute the allocation from current snapshots
after any change, even when it affects a different seller or makes an
already-paid seller negative. Both services expose fees AFTER waiver.
V1 has no promo days. Individual JSON amounts, counters and final balances
fit signed 64-bit. Intermediate sums and products may exceed that range.
