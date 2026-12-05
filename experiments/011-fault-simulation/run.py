import argparse
import json
import random
from collections import Counter

INTENTS={i:i+1 for i in range(5)}
ACTIONS=["send","send","deliver","deliver","duplicate","drop_request","ack","drop_ack","crash"]
def schedule(seed,steps):
    r=random.Random(seed)
    return [(r.choice(ACTIONS),r.randrange(10000)) for _ in range(steps)]

def simulate(actions,idempotent):
    sent=[]
    acks=[]
    done=set()
    charges=Counter()
    first=None
    trace=[]
    def execute(kind,choice):
        if kind=="send":
            pending=sorted(set(INTENTS)-done)
            if pending:
                sent.append(pending[choice%len(pending)])
        elif kind=="deliver" and sent:
            k=sent.pop(choice%len(sent))
            if not idempotent or not charges[k]:
                charges[k]+=1
            acks.append(k)
        elif kind=="duplicate" and sent:
            sent.append(sent[choice%len(sent)])
        elif kind=="drop_request" and sent:
            sent.pop(choice%len(sent))
        elif kind=="ack" and acks:
            done.add(acks.pop(choice%len(acks)))
        elif kind=="drop_ack" and acks:
            acks.pop(choice%len(acks))
        elif kind=="crash":
            sent.clear();acks.clear()
    def step(kind,choice):
        nonlocal first
        execute(kind,choice)
        trace.append([kind,choice])
        if first is None and any(n>1 for n in charges.values()):
            first={"step":len(trace),"trace":list(trace),"charges":dict(charges)}
    for kind,choice in actions:
        step(kind,choice)
    while sent:
        step("deliver",0)
    while acks:
        step("ack",0)
    while len(done)<len(INTENTS):
        step("send",0);step("deliver",0);step("ack",0)
    total=sum(INTENTS[k]*n for k,n in charges.items())
    return {"completed":len(done),"amount":total,"charges":dict(charges),
            "firstViolation":first,"safe":first is None and charges==Counter({k:1 for k in INTENTS})}

parser=argparse.ArgumentParser()
parser.add_argument("--seeds",type=int,default=200)
parser.add_argument("--steps",type=int,default=60)
args=parser.parse_args()
assert args.seeds>0 and args.steps>0
bad=0
good=0
first=None
for seed in range(args.seeds):
    actions=schedule(seed,args.steps)
    a=simulate(actions,False);b=simulate(actions,True)
    assert a["completed"]==b["completed"]==len(INTENTS)
    if not a["safe"]:
        bad+=1
        if first is None:
            assert simulate(schedule(seed,args.steps),False)==a
            first={"seed":seed,"violation":a["firstViolation"],"finalAmount":a["amount"]}
    if not b["safe"]:good+=1
assert bad>0 and good==0
print("RESULT "+json.dumps({"id":"011","seeds":args.seeds,"faultSteps":args.steps,
 "naiveFailures":bad,"idempotentFailures":good,"allCompleted":True,
 "expectedAmount":sum(INTENTS.values()),"firstReplayableFailure":first}))

