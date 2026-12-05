# 016: Consumer-driven API evolution with Pact

Two independently versioned consumers use an inventory provider. The legacy web client requires a flat available count; a mobile fulfillment client requires nested availability, a reservation receipt and tenant-scoped missing behavior. Exercise actual consumer requests against Pact mock servers to generate two Pact files. Verify them against six versions of a real HTTP provider, with provider-state setup requests resetting SQLite for each interaction.

The compatibility matrix is specified before verification: additive evolution passes both consumers; removal of either representation breaks only its consumer; a unit change breaks both; a tenant leak breaks mobile. A sixth provider violates repeat-request idempotency while returning contract-compatible responses. Both Pacts should pass it, but a sequential reservation/read-back test must detect its double decrement.

    python3 experiments/016-pact-api-evolution/run.py

Requires pact-python 3.2.0 and requests. Local HTTP and temporary SQLite only. The Pact verifier must report actual response mismatches, not setup/transport failures. Contract verification does not prove arbitrary sequences or authorization coverage beyond the interactions; a Pact Broker and deployment matrix across published versions remain outside this experiment.
