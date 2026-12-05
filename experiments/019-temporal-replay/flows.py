from datetime import timedelta
from temporalio import workflow

class State:
    def __init__(self):
        self.decision = ""

async def activity_call(name, decision):
    return await workflow.execute_activity(name,decision,result_type=str,
        start_to_close_timeout=timedelta(seconds=5))

@workflow.defn(name="Onboarding")
class Old:
    def __init__(self):
        self.state=State()
    @workflow.signal
    def review(self,decision: str):
        self.state.decision=decision
    @workflow.run
    async def run(self) -> str:
        await workflow.wait_condition(lambda: bool(self.state.decision))
        return await activity_call("record-decision",self.state.decision)

@workflow.defn(name="Onboarding")
class Unsafe:
    def __init__(self):
        self.state=State()
    @workflow.signal
    def review(self,decision: str):
        self.state.decision=decision
    @workflow.run
    async def run(self) -> str:
        await workflow.wait_condition(lambda: bool(self.state.decision))
        await activity_call("audit-review",self.state.decision)
        return await activity_call("record-decision",self.state.decision)

@workflow.defn(name="Onboarding")
class Compatible:
    def __init__(self):
        self.state=State()
    @workflow.signal
    def review(self,decision: str):
        self.state.decision=decision
    @workflow.run
    async def run(self) -> str:
        await workflow.wait_condition(lambda: bool(self.state.decision))
        if workflow.patched("audit-review-v2"):
            await activity_call("audit-review",self.state.decision)
        return await activity_call("record-decision",self.state.decision)

