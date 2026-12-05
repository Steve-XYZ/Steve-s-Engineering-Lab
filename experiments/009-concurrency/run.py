import itertools
import json

# A/B each perform read then commit. All six unique linear extensions.
schedules = sorted(set(itertools.permutations("AABB")))
def run(schedule,atomic):
    balance,accepted=10,0
    observed={}
    for actor in schedule:
        if actor not in observed:
            observed[actor]=balance
        elif (balance if atomic else observed[actor])>=7:
            balance-=7
            accepted+=1
    return balance,accepted

assert run("AABB",False)==(3,1)
unsafe=["".join(s) for s in schedules if run(s,False)!=(3,1)]
safe=["".join(s) for s in schedules if run(s,True)!=(3,1)]
assert unsafe and not safe
print("RESULT "+json.dumps({"id":"009-model","schedules":len(schedules),"unsafeFailures":len(unsafe),
 "safeFailures":len(safe),"firstCounterexample":unsafe[0],"faultyOutcome":run(unsafe[0],False)}))

