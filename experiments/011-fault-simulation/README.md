# 011: Deterministic fault simulation

Question: can durable intent plus idempotency tolerate replay, duplicate messages, lost acknowledgments, reordered delivery and process failure?

Five fixed payment intents have distinct keys and amounts. Both arms receive identical seeded action schedules. The naive provider credits each delivery; the candidate provider deduplicates by operation key. Model a persistent intent list and provider ledger separately from volatile request/ack queues. Inject 60 scheduled actions per seed, then stop faults and drain the network. After every action check that no key was charged more than once; after drain require completion and exact charges. Keep the first failing action prefix and verify replay equality.

    python3 experiments/011-fault-simulation/run.py --seeds 200 --steps 60

This is a tiny TigerBeetle-inspired deterministic simulator, not TigerBeetle's VOPR. It does not execute real networking, storage or process code. Experiment 013 adds real SQLite persistence and subprocess crashes.
