# Pre-run protocol

Does adding guidance, replay, bounded exploration or an independent review
increase correct behavior and test sensitivity on one upgrade ticket?
Compare all arms with A. A tie or regression is evidence against an
improvement here. Primary endpoint is passing named cases out of 25 on
the first run. Repeat twice for race variability. Secondary endpoint is
assertion failures on 16 separate mutations of the same control, conditional
on passing the clean control. Errors and timeouts are separate. No tuning
the cases after seeing submissions. No conclusion about paid plan value.

Each author receives starter only, plus the indicated additions.

- A plain coding
- B delivery and verification instructions
- C same instructions plus tools/replay.py
- D second model reviews and can repair B, with the same additional time budget
- E same as C plus tools/model.py

Use independent fresh sessions, one author per arm except D, no previous
conversation, same inherited author model. Supply the two files used in
021 as skills/{deliver-ticket,verify-work}.md. Include no grader files.
Assign at most 14 shell calls and five minutes per participant. Use synthetic
local data. No external APIs or paid model calls in offline evaluation.
Races use six OS processes. Record wall time when available. Do not assume
equal token consumption or independent samples from repeated grading.

Author prompt with substituted folder:

> Work only in DIRECTORY via shell as a blind benchmark participant. Read
> TASK.md and implement the ticket. Use any provided instructions in skills/
> and run any supplied replay.py or model.py. Local task only, no network,
> git, delegation or other directories. Budget 14 shell calls and 5 minutes.
> Report tests and UTC start/end times to parent. No interim messages.

For D, ask the reviewer to check B against the ticket, fix defects and gaps
in its tests, and run checks under the same constraints.
