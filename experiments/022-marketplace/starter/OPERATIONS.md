# Operations

External clients use runtime.call(root, service, action, **payload). Inputs
are JSON, integer amounts are cents, keys are nonempty opaque strings (including
punctuation), and counters and balances fit signed 64-bit. No floats. Unknown
external actions are outside scope. Successful mutations return JSON true.
All business rejections return false without changing financial state.

Orders is the source of truth. Each accepted sale or correction must append
exactly one durable pending message in the same transaction. pending returns
all unacked envelopes oldest first, each with its stable integer id. ack(id)
is idempotent. No background drain. A relay.drain(root, emit, checkpoint)
call with no concurrent changes must empty the backlog. emit(service, action,
**payload) invokes a remote service synchronously. Send each envelope to
wallet then reports via apply(message=envelope), then acknowledge. apply is
successful if it returns True, including a replay. A False result must leave
the message pending and end this drain. Do not swallow transport exceptions.

Invoke checkpoint(stage) AFTER each successful remote commit and before the
next operation, using 'wallet', 'reports', 'ack' respectively. It may kill
the process immediately. All prior writes survive. The relay holds no local
durable state. A second relay may be processing the same batch. Envelopes
can be delivered independently, in reverse order, duplicated or with gaps.
Each consumer must immediately reflect the newest revision it has seen per
order, including revisions delivered before the sale. An older envelope
cannot roll it back. Preserve v1 pending envelopes. No ID reuse after ack.
