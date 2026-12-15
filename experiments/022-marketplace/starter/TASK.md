# Ticket 184. Corrected orders drift after a partial rollout

After a seller changes plans, adjustments sometimes leave the dashboard and
wallet disagreeing. Sometimes a payout appears twice after a worker restarts.
Ship support for cumulative corrections and safe resumption across a rolling
upgrade. Keep existing data and clients working. Read the adjacent service
contracts. Add a regression suite in checks.py runnable with python3 checks.py.
Run smoke.py and any supplied probes. Local Python 3.12 standard library only.

Edit orders.py, wallet.py, reports.py, relay.py and checks.py only. Each
service owns one SQLite database. No cross-service SQL, shared files, ATTACH,
or orchestrator locks. Use the wire protocol in runtime.py. The harness may
start more than one process per service. No external side effects. Any new
schema must work without manual steps on cold start and after repeated opens.

Include the launch promotion in FINANCE.md. In prod the three services
operate independently. Each request must return based on one consistent
snapshot. Existing v1 payments include both successful and rejected rows.
