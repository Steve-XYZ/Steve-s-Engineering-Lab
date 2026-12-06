from dataclasses import dataclass
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError


@dataclass(frozen=True)
class Order:
    tenant: int
    order_id: int
    quantity: int


@workflow.defn
class Fulfillment:
    @workflow.run
    async def run(self, order: Order) -> str:
        async def call(name: str) -> str:
            return await workflow.execute_activity(
                name,
                order,
                result_type=str,
                start_to_close_timeout=timedelta(seconds=6),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(milliseconds=100),
                    maximum_interval=timedelta(milliseconds=200),
                    maximum_attempts=3,
                ),
            )

        if await call("reserve") == "insufficient":
            return "insufficient"
        try:
            outcome = await call("dispatch")
        except ActivityError:
            return "pending"
        if outcome == "blocked":
            return outcome
        if outcome == "rejected":
            return await call("release")
        return await call("ship")
