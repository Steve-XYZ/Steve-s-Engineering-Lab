import json
def split(total,count,broken=False):
    q,r=divmod(total,count)
    return q,0 if broken and total>1000 else r
def valid(total,count,parts):
    q,r=parts
    return 0<=r<count and q>=0 and q*count+r==total
cases=[(n,k) for n in range(101) for k in range(1,17)]
assert all(valid(n,k,split(n,k)) for n,k in cases)
assert all(valid(n,k,split(n,k,True)) for n,k in cases)
assert not valid(1001,2,split(1001,2,True))
print("RESULT "+json.dumps({"id":"012-bounded","examples":len(cases),"cleanFailures":0,
 "faultDetectedByBoundedTests":False,"outsideBoundCounterexample":{"total":1001,"count":2,"actual":split(1001,2,True)}}))

