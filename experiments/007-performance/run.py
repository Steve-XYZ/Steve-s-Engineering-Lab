import json
import statistics
from time import perf_counter_ns
rows = [(i % 128, i % 17 + 1) for i in range(10000)]
expected = [sum((a+128*j)%17+1 for j in range((9999-a)//128+1)) for a in range(128)]
def scan():
    return [sum(n for a,n in rows if a==key) for key in range(128)]
def indexed():
    out=[0]*128
    for a,n in rows:
        out[a]+=n
    return out
assert scan()==indexed()==expected
timings={"scan":[],"indexed":[]}
for i in range(2):
    scan(); indexed()
for i in range(9):
    pair=[scan,indexed] if i%2==0 else [indexed,scan]
    for fn in pair:
        t=perf_counter_ns()
        result=fn()
        elapsed=perf_counter_ns()-t
        assert result==expected
        timings[fn.__name__].append(elapsed)
print("RESULT "+json.dumps({"id":"007-python","events":len(rows),"accounts":128,
 "samplesNs":timings,"medianNs":{k:statistics.median(v) for k,v in timings.items()},"correctness":True}))

