from datetime import timedelta
from temporalio import workflow
from temporalio.common import RetryPolicy

@workflow.defn
class OrderFlow:
    def __init__(self):
        self.decision=""
    @workflow.signal
    def review(self,decision: str):
        self.decision=decision
    @workflow.run
    async def run(self,order: dict) -> str:
        await workflow.wait_condition(lambda: bool(self.decision))
        if self.decision=="decline":
            return "declined"
        retry=RetryPolicy(initial_interval=timedelta(milliseconds=100),
                          maximum_interval=timedelta(milliseconds=200),maximum_attempts=5)
        async def call(name):
            return await workflow.execute_activity(name,order,result_type=str,
                start_to_close_timeout=timedelta(seconds=5),retry_policy=retry)
        if await call("reserve")=="insufficient":
            return "insufficient"
        # Only a definitive provider rejection permits compensation. An exhausted
        # retry with unknown external outcome must fail, not silently release.
        if await call("dispatch")=="rejected":
            await call("release")
            return "compensated"
        await call("ship")
        return "shipped"
