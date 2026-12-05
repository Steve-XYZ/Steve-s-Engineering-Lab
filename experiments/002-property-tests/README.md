# 002: Property tests versus examples

Question: can generated operation histories find additional ledger defects without rejecting the clean implementation?

Two accounts begin at 10 and 0 minor units. Only positive integer amounts and valid accounts are allowed. Transfers preserve total funds. Accepted IDs are idempotent; rejected IDs can be reused. A reversal inverts an accepted original operation once if balances remain nonnegative. The independent event-history oracle recomputes balances instead of using the candidate's incremental state.

The conventional suite includes ten hand-written histories. The other arm uses those histories plus fast-check, four fixed seeds, 500 histories per seed and shrinking. Test both on the clean candidate and 24 named, witnessed faults. Retain the first shrunk counterexample and replay seed/path per fault. Witnesses establish that faults are non-equivalent, not inputs to either suite.

Run from root after npm install:

    node experiments/002-property-tests/run.mjs

The same author specified tests and faults; this is not blind or a holdout benchmark. The generated arm uses more executions. Do not generalize detection rates to production or claim equal-cost comparisons.
