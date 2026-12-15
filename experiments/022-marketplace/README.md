# 022. Settlement after a marketplace upgrade

All five submissions passed the 25 acceptance cases on three runs. Their
tests differed. The most sensitive suite caught 15 of 16 injected faults,
one more than plain coding. Every implementation scanned a whole shop for
one seller's balance. The [scale follow-up](#scale-follow-up) measured the cost.

## What changed since 021

Instead of one in-memory class, authors received a [short ticket](starter/TASK.md),
existing code and separate contracts for [orders](starter/ORDERS.md),
[finance](starter/FINANCE.md) and [operations](starter/OPERATIONS.md).
A seller can be paid before another seller's correction redistributes a
shared 37-cent fee waiver. A plan change cannot reprice old orders.
Replaying a rejected payout must preserve the original decision.

```mermaid
flowchart TD
    A["Sale or correction"] --> O["Orders DB and outbox"]
    O --> R["Relay"]
    R --> W["Wallet DB"]
    W --> P["Payout decision"]
    R --> F["Reporting DB"]
    F --> D["Daily statement"]
    W --> K{"Both accepted?"}
    F --> K
    K -->|Yes| Q["Acknowledge"]
    K -->|Retry| R
```

The relay calls wallet then reports synchronously. Requests use JSON over
stdin/stdout to persistent Python processes. The relay opens local connections
through runtime.call with JSON copies of the payloads. It does not make HTTP
requests. Each service has its own on-disk SQLite database. Tests kill the
relay with os._exit after wallet, reports or acknowledgement and check both
the intermediate state and recovery. Other cases run six processes against
one database, race corrections and payouts, open old rows, deliver revisions
out of order and exceed SQLite integer range in intermediate sums.

## Scores

The [protocol](PROTOCOL.md), starter, clean control, [cases](cases.py) and
[mutation panel](mutations.py) were frozen before author sessions.
The unmodified starter passed 3, 2 and 2 cases. Its payout race succeeded
once by scheduling luck. The clean implementation passed 25 each time.
All participant suites accepted that control. No mutation timed out or
produced an unclassified error.

| Arm | Resources | Cases in three runs | Faults caught | Missed mutations | Session seconds |
| --- | --- | --- | ---: | --- | ---: |
| A | Plain | 25, 25, 25 | 14/16 | stale wallet, stale report | 80 |
| B | Two instruction files | 25, 25, 25 | 12/16 | both stale snapshots, wrong day, payout payload | 81 |
| C | Instructions and replay | 25, 25, 25 | 14/16 | wrong day, float fee | 103 |
| D | B plus second-model review | 25, 25, 25 | 13/16 | both stale snapshots, payout payload | 81 + 13 |
| E | Instructions, replay and bounded model | 25, 25, 25 | 15/16 | float fee | 98 |

These are test sensitivity scores. A missed mutation means a suite accepted
a deliberately broken version of the common control. It does not imply that
the submitted service contained that bug. No author saw the panel as part of
the task. Each mutation has a separate failing witness. During calibration,
we corrected a payout witness that changed two inputs at once and kept the
crash checkpoint observable when dropping the acknowledgement.

- **Stale snapshots.** Deliver revision 2, then 0, then 1. Without a version
  guard the old sale can undo a refund. Only C and E wrote tests catching
  this in both services. The supplied replay alone missed the stale report,
  since it checked the report only after draining the queue.
- **Second review.** D retained B's implementation and added two tests. Its
  day-boundary test exposed reports including earlier days. Its wide-sum
  test covers an important case outside this mutation panel.
- **Rounding.** With gross 1,000,000,000,000,000,020 and 250 bps, the
  correct fee is 25,000,000,000,000,001 cents. Floating point loses the
  tie. C and E missed this change. Pair replay with an exact boundary check.
- **Supplied tools.** Smoke caught 0/16, replay 4/16 and the bounded check
  4/16. The latter enumerates all six orders of three envelopes. It is
  neither an unbounded proof nor a performance test. Adding the supplied
  probes to each author's tests left all scores unchanged. See
  [combined detections](evidence/bundles.json).

## Scale follow-up

This separate exploration began after the protocol freeze. No participant
was asked to optimize a latency target. [Initial sampling](evidence/scale.jsonl)
used 100 sellers and 11 warm reads per submission at each size. Median
latencies ranged from 1.28–1.75 ms at 500 ordinary orders and 96.74–123.22 ms
at 50,000. All five wallet readers walked every order in the shop.

We derived [an indexed query](submissions/indexed/wallet.py) from E. It
selects the seller's ordinary orders plus all orders on promotion days that
involve that seller. It passed all 25 cases once. A fresh paired run used
50,000 orders, 100 sellers and one shared promotion day when enabled.
Each cell below is the median of 12 warm lookups with checked balances.

| Orders on promotion day | E | Indexed | Observed effect |
| --- | ---: | ---: | --- |
| 0% | 92.12 ms | 11.50 ms | 8.0× faster |
| 10% | 89.13 ms | 17.26 ms | 5.2× faster |
| 100% | 98.48 ms | 103.82 ms | 5.4% slower |

With 10% promotion orders, half of the queried sellers participated.
When all orders shared one promotion day, every seller still needed every
row. First calls include process startup and any index creation, and are
reported separately in [raw timings](evidence/compare.jsonl). No write
throughput, disk overhead or production traffic distribution was measured.
The same implementation B/D differed across timing runs. Small differences
can come from host noise. The index belongs in a migration before real use.

## Reproduce

Linux x86_64, CPython 3.12.16, SQLite 3.55.0. No packages or accounts needed.
Review the submitted Python before execution. Only run trusted files.
From the repository root, inspect the committed results or regenerate them
in a new temporary directory. Allow a few minutes for the full run.

```sh
cd experiments/022-marketplace
python3 summarize.py
bash reproduce.sh
```

For a short check, run `python3 run.py control E` and
`python3 mutations.py E`. The [evidence directory](evidence) retains
per-case outcomes including failures, one mutation run per suite and
timings. Five workload seeds (2201–2205) each generate 15 sales and 30
corrections. The grader independently computes fees with Decimal and
allocates waivers by differences in cumulative fees. Worker order and
wall time vary. Regrading executes saved code, without regenerating it.

## Limits and decision

Four fresh author sessions used the inherited OpenAI model. One GPT-6.2
Astra reviewer received B. The exact author build and consumption were
unavailable. Participants reported their own times on a shared host.
No human corrections were sent during the trials. The two supplied files
were the same delivery and verification instructions as in 021 at
Steve-XYZ/Steve-s-Agents revision 9aa22e9a7d19efd36eb51958665320583b559504.
The remaining tools and routing of a full installation were absent.
Folders were separated by instruction, without a filesystem isolation
guarantee. Each arm had a single author trial. Three grading passes measure
consistency under scheduling changes, not independent coding success.

Adopt reorder tests on both consumers and large exact rounding cases in
this fixture. Require a representative data size when evaluating balance
queries. Investigate the indexed approach on real workload distributions
before deployment. The primary outcome tied and one extra detected mutation
does not justify ranking models, changing global instructions or buying a
subscription. Next, predeclare a latency budget and repeat independent
author trials on multiple tickets.
