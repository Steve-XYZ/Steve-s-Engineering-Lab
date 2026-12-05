from datetime import timedelta
from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

@workflow.defn
class Fulfillment:
    def __init__(self):
        self.approved = False

    @workflow.signal
    def approve(self):
        self.approved = True

    @workflow.run
    async def run(self, order: str) -> str:
        await workflow.wait_condition(lambda: self.approved)
        retry = RetryPolicy(initial_interval=timedelta(milliseconds=100),
                            maximum_interval=timedelta(milliseconds=100),
                            maximum_attempts=5)
        async def call(name):
            return await workflow.execute_activity(name, order, result_type=str,
                start_to_close_timeout=timedelta(seconds=5), retry_policy=retry)
        await call("reserve")
        try:
            await call("ship")
        except ActivityError:
            await call("release")
            return "compensated"
        await call("complete")
        return "shipped"

