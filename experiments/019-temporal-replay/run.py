import asyncio
import json
import os
from pathlib import Path
from temporalio import activity
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker, Replayer
from temporalio.workflow import NondeterminismError
from flows import Old, Unsafe, Compatible

artifacts=Path(__file__).resolve().parent/"artifacts"
artifacts.mkdir(exist_ok=True)

@activity.defn(name="record-decision")
async def record(decision: str) -> str:
    return decision

@activity.defn(name="audit-review")
async def audit(decision: str) -> str:
    return "audit:"+decision

async def generate(client,definition,label):
    histories=[]
    async with Worker(client,task_queue="lab-019-"+label,
                      workflows=[definition],activities=[record,audit]):
        for i,decision in enumerate(["approved","rejected","manual-review"]):
            handle=await client.start_workflow(definition.run,
                id=f"onboarding-{label}-{i}",task_queue="lab-019-"+label)
            await handle.signal("review",decision)
            assert await asyncio.wait_for(handle.result(),timeout=15)==decision
            history=await handle.fetch_history()
            (artifacts/f"{label}-{i}.json").write_text(history.to_json())
            names=[e.activity_task_scheduled_event_attributes.activity_type.name for e in history.events
                if e.HasField("activity_task_scheduled_event_attributes")]
            assert names==(["record-decision"] if label=="old" else ["audit-review","record-decision"])
            histories.append(history)
    return histories

async def main():
    env=await WorkflowEnvironment.start_local(dev_server_existing_path=os.environ["TEMPORAL_BIN"])
    async with env:
        old=await generate(env.client,Old,"old")
        unsafe=await generate(env.client,Unsafe,"unsafe-fresh")
        new=await generate(env.client,Compatible,"compatible-fresh")
    rejected=[]
    for history in old:
        await Replayer(workflows=[Old]).replay_workflow(history)
        try:
            await Replayer(workflows=[Unsafe]).replay_workflow(history)
        except NondeterminismError as err:
            rejected.append(str(err))
        else:
            raise AssertionError("unsafe replay unexpectedly passed")
        await Replayer(workflows=[Compatible]).replay_workflow(history)
    for history in new:
        await Replayer(workflows=[Compatible]).replay_workflow(history)
    print("RESULT "+json.dumps({"id":"019","oldHistories":len(old),"unsafeFreshPassed":len(unsafe),
        "unsafeOldRejected":len(rejected),"compatibleOldPassed":len(old),"compatibleNewPassed":len(new),
        "diagnostics":rejected}))

if __name__=="__main__":
    asyncio.run(main())

