# 021. Can a second model or stronger checks improve a settlement repair?

On this task the baseline tied every alternative. All four implementations passed
1,555 histories. Each original suite caught 19 of 20 mutations. A second model
reviewed B and kept both files unchanged. The same test gap survived every arm.

## What escaped

Every author tried an unknown event on an absent payment. Even a handler that
routes every non-capture event to refunds rejects that input. To distinguish
the two behaviors, open a payment first.

| Step | Correct balance | Faulty balance |
| --- | ---: | ---: |
| Capture 10 cents | 10 | 10 |
| Send an unsupported void for 1 cent with a new delivery ID | 10 | 9 |

The submitted code handled this correctly. The injected variant in faults.py
exposed a weakness in the tests. After scoring, [one extra check](followup.py)
raised every bundle to 20/20. That result uses knowledge of the fault and
does not count toward the original comparison.

## Design and results

The hypothesis was that more support would reduce failed histories or detect
more faults than a plain coding session without rejecting clean behavior.
A tie provides no evidence of added benefit on this task.

All sessions received the [same contract](starter/TASK.md), an intentionally
faulty implementation and a passing smoke test. Limits, fees, retries, changed
payloads and outstanding callbacks are part of the contract. Commits run
serially in a chosen order. This models overlapping requests without real
threads, persistent storage, network calls or crash recovery.

| Arm | Resources | Failed histories | Original bundle | Reported seconds |
| --- | --- | ---: | ---: | ---: |
| Starter | Smoke only | 1,555 | 0/20 | n/a |
| A | Plain coding | 0 | 19/20 | 32 |
| B | Delivery and verification guidance | 0 | 19/20 | 32 |
| C | B guidance plus three replay tapes | 0 | 19/20 | 32 |
| D | Independent second-model review of B | 0 | 19/20 | 32 + 2 |
| E | C resources plus bounded state exploration | 0 | 19/20 | 27 |

A, B, C and E used fresh sessions with the same inherited coding model. D
used a separate GPT-6.2 Astra reviewer. Its input and output are exactly B,
so only B is stored. The comparison is within OpenAI. No Claude or Gemini
session ran. The parent session did not expose the precise inherited build
or per-session usage. Times are participant-reported clock intervals on a
shared host. No human corrections were supplied during the trials. Token
cost, peak memory and actual operator effort were not measured.

The starter's seen set has the wrong shape after the first commit. That
alone explains the universal starter failure. The count cannot measure
how many distinct defects were fixed. Each submitted implementation has
the same logic. This is one small task, one run per coding condition and
one review, with no statistical basis for ranking models or speed.

## Independent grading

- [grade.py](grade.py) reconstructs accepted postings and recomputes fees
  with exact fractions. It checks state after each prepare and commit,
  decisions, consumed IDs and input limits. The workload includes 1,024
  ordered histories, 31 targeted histories and 500 seeded schedules
  (seed 21021). The first failing case and step are one-based.
- [faults.py](faults.py) makes 20 separate edits to a common clean control.
  The grader distinguished all 20 from the clean control. All seven original
  suites accepted that control. The runner fails on unexpected test errors.
- Smoke detected 0 faults, replay alone 3 and the bounded checker alone 11.
  Each author's tests alone detected 19. Bundle scores count the union.
  [model.py](model.py) exhausts 4,096 length-three sequences over two IDs,
  two operations and four amounts for one shop and payment. This is a finite
  refinement check. No proof over arbitrary histories or Lean run was made.
- The task was frozen before coding. The evaluator and mutation panel were
  written separately during and after the sessions, with some submissions
  already visible to the experimenter. Participants had separate folders by
  instruction. They did not receive the grading files. The study was exploratory,
  without preregistration or enforced filesystem isolation.

## Reproduce the scores

Linux x86_64, CPython 3.12.16, standard library only. Allow one minute locally.
The runner executes the checked-in Python submissions. Review changes to those
files before running. It does not call a model or require an account.

```sh
cd experiments/021-agent-settlement
python3 run.py > /tmp/settlement-results.json
diff -u results.json /tmp/settlement-results.json
```

The first scoring run took 15.117 seconds. With the post hoc check included,
two runs took 10.452 and 12.097 seconds and produced byte-identical JSON.
[results.json](results.json) contains fault names, witness indices, original
and follow-up results. These reruns grade saved files, not fresh generations.

## Repeat the live protocol

Copy starter into a separate folder per author. For B, C and E copy
shared/{deliver-ticket,verify-work}/SKILL.md from Steve-XYZ/Steve-s-Agents
at 9aa22e9a7d19efd36eb51958665320583b559504 into skills/ as
deliver-ticket.md and verify-work.md respectively. This requires access to
that repository. Only the two top-level instructions were supplied. Full
installation, referenced helpers and automatic skill routing were outside
this trial. Add replay.py to C and E, and model.py to E. Start each session
without prior conversation. The working prompt, with directory substituted, was

> You are a coding participant in a blind experiment. Work only in DIRECTORY via shell.
> Read TASK.md and solve it. Use any provided skills in skills/ and local test
> tools replay.py and model.py if present. Local assignment only, no git,
> network, delegation, other directories, or publishing. Edit only settlement.py
> and checks.py. Budget 6 shell calls, 3 minutes. Report tests and elapsed clock
> (date -u) briefly to parent, no interim messages.

For D copy completed B to a new directory and ask a fresh second model to
review implementation and tests against TASK.md, correct demonstrated gaps,
and run checks and smoke under the same per-session limits. D has extra
review budget. Save any changed D separately and adjust the runner's B alias
before scoring a new trial.

## Decision

Adopt state-sensitive negative tests in this fixture. Exercise a rejected
operation in a state where the most plausible wrong handler would accept it.
Keep the regression separate from future blind scoring. Investigate stronger
workflows on fresh tasks with a frozen fault panel and repeated trials before
paying for routine extra reviews. This run cannot establish subscription value.
